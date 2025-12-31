"""
极简在线购物网站 - 单文件版本
运行: python app.py
访问: http://localhost:5000
"""

import os
import sqlite3
from datetime import datetime
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

from flask import Flask, render_template_string, request, redirect, url_for, session, flash

# ==================== 数据库初始化 ====================
def init_db():
    """初始化数据库"""
    conn = sqlite3.connect('shop.db')
    cursor = conn.cursor()
    
    # 用户表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        is_admin BOOLEAN DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # 商品表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT,
        price REAL NOT NULL,
        stock INTEGER DEFAULT 0,
        category TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')
    
    # 购物车表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS cart (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER DEFAULT 1,
        FOREIGN KEY (user_id) REFERENCES users(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    ''')
    
    # 订单表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        total REAL NOT NULL,
        status TEXT DEFAULT 'pending',
        address TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    ''')
    
    # 订单项表
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER NOT NULL,
        product_id INTEGER NOT NULL,
        quantity INTEGER NOT NULL,
        price REAL NOT NULL,
        FOREIGN KEY (order_id) REFERENCES orders(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    ''')
    
    # 添加一些示例商品
    cursor.execute("SELECT COUNT(*) FROM products")
    if cursor.fetchone()[0] == 0:
        sample_products = [
            ('笔记本电脑', '高性能游戏笔记本', 6999.99, 10, '电子产品'),
            ('智能手机', '最新款旗舰手机', 3999.99, 20, '电子产品'),
            ('T恤', '纯棉舒适T恤', 99.99, 50, '服装'),
            ('牛仔裤', '时尚修身牛仔裤', 199.99, 30, '服装'),
            ('咖啡机', '全自动咖啡机', 899.99, 5, '家电'),
            ('书籍', '编程入门指南', 59.99, 100, '图书'),
        ]
        cursor.executemany(
            "INSERT INTO products (name, description, price, stock, category) VALUES (?, ?, ?, ?, ?)",
            sample_products
        )
    
    # 创建默认管理员
    cursor.execute("SELECT COUNT(*) FROM users WHERE username='admin'")
    if cursor.fetchone()[0] == 0:
        admin_password = generate_password_hash('admin123')
        cursor.execute(
            "INSERT INTO users (username, email, password, is_admin) VALUES (?, ?, ?, ?)",
            ('admin', 'admin@shop.com', admin_password, 1)
        )
    
    conn.commit()
    conn.close()

# ==================== Flask应用 ====================
app = Flask(__name__)
app.secret_key = 'dev-secret-key-123'
init_db()

# ==================== 数据库辅助函数 ====================
def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect('shop.db')
    conn.row_factory = sqlite3.Row  # 返回字典格式
    return conn

def query_db(query, args=(), one=False):
    """执行查询"""
    conn = get_db()
    cur = conn.execute(query, args)
    rv = cur.fetchall()
    cur.close()
    conn.close()
    return (rv[0] if rv else None) if one else rv

def execute_db(query, args=()):
    """执行更新/插入"""
    conn = get_db()
    cur = conn.execute(query, args)
    conn.commit()
    cur.close()
    conn.close()

# ==================== 装饰器 ====================
def login_required(f):
    """登录要求装饰器"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('请先登录')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    """管理员要求装饰器"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('请先登录')
            return redirect(url_for('login'))
        
        user = query_db('SELECT * FROM users WHERE id = ?', [session['user_id']], one=True)
        if not user or not user['is_admin']:
            flash('需要管理员权限')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

# ==================== HTML模板函数 ====================
def render_template(template_content, **context):
    """渲染模板"""
    base_template = '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>{{ title }} - 简单商店</title>
        <style>
            * { margin: 0; padding: 0; box-sizing: border-box; }
            body { font-family: Arial, sans-serif; line-height: 1.6; padding: 20px; }
            .container { max-width: 1200px; margin: 0 auto; }
            .header { background: #333; color: white; padding: 1rem; margin-bottom: 2rem; }
            .nav { display: flex; justify-content: space-between; align-items: center; }
            .nav a { color: white; text-decoration: none; margin: 0 10px; }
            .nav a:hover { text-decoration: underline; }
            .flash { padding: 10px; margin: 10px 0; border-radius: 5px; }
            .flash.success { background: #d4edda; color: #155724; }
            .flash.error { background: #f8d7da; color: #721c24; }
            .flash.info { background: #d1ecf1; color: #0c5460; }
            .products { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 20px; margin: 20px 0; }
            .product-card { border: 1px solid #ddd; padding: 15px; border-radius: 5px; }
            .product-card h3 { margin-bottom: 10px; }
            .product-card .price { color: #e44d26; font-weight: bold; font-size: 1.2em; }
            .product-card .stock { color: #666; font-size: 0.9em; }
            .btn { display: inline-block; padding: 8px 16px; background: #007bff; color: white; border: none; border-radius: 4px; cursor: pointer; text-decoration: none; }
            .btn:hover { background: #0056b3; }
            .btn-danger { background: #dc3545; }
            .btn-danger:hover { background: #c82333; }
            .btn-success { background: #28a745; }
            .btn-success:hover { background: #218838; }
            .form-group { margin-bottom: 15px; }
            .form-control { width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px; }
            .cart-table { width: 100%; border-collapse: collapse; margin: 20px 0; }
            .cart-table th, .cart-table td { border: 1px solid #ddd; padding: 10px; text-align: left; }
            .order-status { padding: 5px 10px; border-radius: 3px; display: inline-block; }
            .pending { background: #ffc107; }
            .shipped { background: #17a2b8; color: white; }
            .delivered { background: #28a745; color: white; }
            .cancelled { background: #6c757d; color: white; }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <div class="nav">
                    <div>
                        <a href="/">首页</a>
                        <a href="/products">所有商品</a>
                        {% if 'user_id' in session %}
                        <a href="/cart">购物车</a>
                        <a href="/orders">我的订单</a>
                        {% endif %}
                        {% if session.get('is_admin') %}
                        <a href="/admin">管理</a>
                        {% endif %}
                    </div>
                    <div>
                        {% if 'user_id' in session %}
                        <span>欢迎, {{ session.username }}</span>
                        <a href="/logout">退出</a>
                        {% else %}
                        <a href="/login">登录</a>
                        <a href="/register">注册</a>
                        {% endif %}
                    </div>
                </div>
            </div>
            
            {% with messages = get_flashed_messages(with_categories=true) %}
                {% if messages %}
                    {% for category, message in messages %}
                        <div class="flash {{ category }}">{{ message }}</div>
                    {% endfor %}
                {% endif %}
            {% endwith %}
            
            ''' + template_content + '''
        </div>
    </body>
    </html>
    '''
    return render_template_string(base_template, **context)

# ==================== 页面路由 ====================

@app.route('/')
def index():
    """首页"""
    products = query_db('SELECT * FROM products LIMIT 6')
    template = '''
        <h1>欢迎来到简单商店</h1>
        <h2>精选商品</h2>
        <div class="products">
            {% for product in products %}
            <div class="product-card">
                <h3>{{ product.name }}</h3>
                <p>{{ product.description }}</p>
                <div class="price">￥{{ "%.2f"|format(product.price) }}</div>
                <div class="stock">库存: {{ product.stock }}</div>
                {% if 'user_id' in session %}
                <form action="/cart/add" method="post" style="margin-top: 10px;">
                    <input type="hidden" name="product_id" value="{{ product.id }}">
                    <button type="submit" class="btn">加入购物车</button>
                </form>
                {% endif %}
            </div>
            {% endfor %}
        </div>
        <div style="margin-top: 30px;">
            <a href="/products" class="btn btn-success">浏览所有商品</a>
        </div>
    '''
    return render_template(template, title='首页', products=products)

@app.route('/products')
def products():
    """商品列表"""
    category = request.args.get('category')
    search = request.args.get('search')
    
    query = "SELECT * FROM products WHERE 1=1"
    params = []
    
    if category:
        query += " AND category = ?"
        params.append(category)
    
    if search:
        query += " AND (name LIKE ? OR description LIKE ?)"
        params.append(f'%{search}%')
        params.append(f'%{search}%')
    
    query += " ORDER BY created_at DESC"
    
    products_list = query_db(query, params)
    categories = query_db("SELECT DISTINCT category FROM products WHERE category IS NOT NULL")
    
    template = '''
        <h1>所有商品</h1>
        
        <form method="get" style="margin-bottom: 20px; display: flex; gap: 10px; align-items: flex-end;">
            <div style="flex: 1;">
                <label>搜索:</label>
                <input type="text" name="search" placeholder="输入商品名称或描述..." value="{{ request.args.get('search', '') }}" class="form-control">
            </div>
            <div style="flex: 1;">
                <label>分类:</label>
                <select name="category" class="form-control">
                    <option value="">所有分类</option>
                    {% for cat in categories %}
                    <option value="{{ cat.category }}" {% if request.args.get('category') == cat.category %}selected{% endif %}>
                        {{ cat.category }}
                    </option>
                    {% endfor %}
                </select>
            </div>
            <div>
                <button type="submit" class="btn">筛选</button>
                <a href="/products" class="btn">重置</a>
            </div>
        </form>
        
        <div class="products">
            {% for product in products %}
            <div class="product-card">
                <h3>{{ product.name }}</h3>
                <p>{{ product.description }}</p>
                <div class="price">￥{{ "%.2f"|format(product.price) }}</div>
                <div class="stock">库存: {{ product.stock }}</div>
                {% if product.stock > 0 %}
                    {% if 'user_id' in session %}
                    <form action="/cart/add" method="post" style="margin-top: 10px;">
                        <input type="hidden" name="product_id" value="{{ product.id }}">
                        <button type="submit" class="btn">加入购物车</button>
                    </form>
                    {% else %}
                    <a href="/login" class="btn">登录购买</a>
                    {% endif %}
                {% else %}
                    <span style="color: red;">已售罄</span>
                {% endif %}
            </div>
            {% endfor %}
        </div>
        
        {% if not products %}
        <p style="text-align: center; padding: 40px;">没有找到相关商品</p>
        {% endif %}
    '''
    return render_template(template, title='商品列表', products=products_list, categories=categories)

# ==================== 用户认证 ====================

@app.route('/register', methods=['GET', 'POST'])
def register():
    """用户注册"""
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        if password != confirm_password:
            flash('两次密码不一致', 'error')
            return redirect(url_for('register'))
        
        # 检查用户是否存在
        existing = query_db('SELECT id FROM users WHERE username = ? OR email = ?', [username, email], one=True)
        if existing:
            flash('用户名或邮箱已存在', 'error')
            return redirect(url_for('register'))
        
        # 创建用户
        hashed_password = generate_password_hash(password)
        execute_db('INSERT INTO users (username, email, password) VALUES (?, ?, ?)', 
                  [username, email, hashed_password])
        
        flash('注册成功！请登录', 'success')
        return redirect(url_for('login'))
    
    template = '''
        <h1>用户注册</h1>
        <form method="post" style="max-width: 400px;">
            <div class="form-group">
                <label>用户名:</label>
                <input type="text" name="username" class="form-control" required>
            </div>
            <div class="form-group">
                <label>邮箱:</label>
                <input type="email" name="email" class="form-control" required>
            </div>
            <div class="form-group">
                <label>密码:</label>
                <input type="password" name="password" class="form-control" required>
            </div>
            <div class="form-group">
                <label>确认密码:</label>
                <input type="password" name="confirm_password" class="form-control" required>
            </div>
            <button type="submit" class="btn">注册</button>
            <p style="margin-top: 10px;">
                已有账户？<a href="/login">立即登录</a>
            </p>
        </form>
    '''
    return render_template(template, title='注册')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """用户登录"""
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = query_db('SELECT * FROM users WHERE username = ?', [username], one=True)
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['is_admin'] = bool(user['is_admin'])
            flash('登录成功！', 'success')
            return redirect(url_for('index'))
        else:
            flash('用户名或密码错误', 'error')
    
    template = '''
        <h1>用户登录</h1>
        <form method="post" style="max-width: 400px;">
            <div class="form-group">
                <label>用户名:</label>
                <input type="text" name="username" class="form-control" required>
            </div>
            <div class="form-group">
                <label>密码:</label>
                <input type="password" name="password" class="form-control" required>
            </div>
            <button type="submit" class="btn">登录</button>
            <p style="margin-top: 10px;">
                没有账户？<a href="/register">立即注册</a>
            </p>
            <div style="background: #f8f9fa; padding: 10px; margin-top: 15px; border-radius: 4px;">
                <p style="margin: 0; font-size: 0.9em;">测试账户:</p>
                <p style="margin: 0; font-size: 0.9em;">管理员: admin / admin123</p>
            </div>
        </form>
    '''
    return render_template(template, title='登录')

@app.route('/logout')
def logout():
    """用户退出"""
    session.clear()
    flash('已退出登录', 'info')
    return redirect(url_for('index'))

# ==================== 购物车功能 ====================

@app.route('/cart')
@login_required
def cart():
    """查看购物车"""
    cart_items = query_db('''
        SELECT c.*, p.name, p.price, p.stock 
        FROM cart c 
        JOIN products p ON c.product_id = p.id 
        WHERE c.user_id = ?
    ''', [session['user_id']])
    
    total = sum(item['price'] * item['quantity'] for item in cart_items)
    
    template = '''
        <h1>我的购物车</h1>
        {% if cart_items %}
        <table class="cart-table">
            <thead>
                <tr>
                    <th>商品</th>
                    <th>单价</th>
                    <th>数量</th>
                    <th>小计</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>
                {% for item in cart_items %}
                <tr>
                    <td>{{ item.name }}</td>
                    <td>￥{{ "%.2f"|format(item.price) }}</td>
                    <td>
                        <form action="/cart/update" method="post" style="display: inline;">
                            <input type="hidden" name="item_id" value="{{ item.id }}">
                            <input type="number" name="quantity" value="{{ item.quantity }}" min="1" max="{{ item.stock }}" style="width: 60px;">
                            <button type="submit" class="btn">更新</button>
                        </form>
                    </td>
                    <td>￥{{ "%.2f"|format(item.price * item.quantity) }}</td>
                    <td>
                        <a href="/cart/remove/{{ item.id }}" class="btn btn-danger" onclick="return confirm('确定删除吗？')">删除</a>
                    </td>
                </tr>
                {% endfor %}
            </tbody>
            <tfoot>
                <tr>
                    <td colspan="3" style="text-align: right;"><strong>总计:</strong></td>
                    <td colspan="2"><strong>￥{{ "%.2f"|format(total) }}</strong></td>
                </tr>
            </tfoot>
        </table>
        
        <div style="margin-top: 20px;">
            <a href="/checkout" class="btn btn-success">去结算</a>
            <a href="/products" class="btn">继续购物</a>
            <form action="/cart/clear" method="post" style="display: inline;">
                <button type="submit" class="btn btn-danger" onclick="return confirm('确定清空购物车吗？')">清空购物车</button>
            </form>
        </div>
        {% else %}
        <p>购物车为空</p>
        <a href="/products" class="btn">去购物</a>
        {% endif %}
    '''
    return render_template(template, title='购物车', cart_items=cart_items, total=total)

@app.route('/cart/add', methods=['POST'])
@login_required
def add_to_cart():
    """添加到购物车"""
    product_id = request.form['product_id']
    
    # 检查商品是否存在
    product = query_db('SELECT * FROM products WHERE id = ?', [product_id], one=True)
    if not product:
        flash('商品不存在', 'error')
        return redirect(url_for('products'))
    
    if product['stock'] <= 0:
        flash('商品已售罄', 'error')
        return redirect(url_for('products'))
    
    # 检查是否已在购物车
    existing = query_db('SELECT * FROM cart WHERE user_id = ? AND product_id = ?', 
                       [session['user_id'], product_id], one=True)
    
    if existing:
        # 更新数量
        if existing['quantity'] < product['stock']:
            execute_db('UPDATE cart SET quantity = quantity + 1 WHERE id = ?', [existing['id']])
            flash('商品数量已增加', 'success')
        else:
            flash('库存不足', 'error')
    else:
        # 添加到购物车
        execute_db('INSERT INTO cart (user_id, product_id) VALUES (?, ?)', 
                  [session['user_id'], product_id])
        flash('已添加到购物车', 'success')
    
    return redirect(request.referrer or url_for('products'))

@app.route('/cart/update', methods=['POST'])
@login_required
def update_cart():
    """更新购物车商品数量"""
    item_id = request.form['item_id']
    quantity = int(request.form['quantity'])
    
    # 验证购物车项属于当前用户
    cart_item = query_db('SELECT c.*, p.stock FROM cart c JOIN products p ON c.product_id = p.id WHERE c.id = ? AND c.user_id = ?', 
                        [item_id, session['user_id']], one=True)
    
    if not cart_item:
        flash('购物车项不存在', 'error')
        return redirect(url_for('cart'))
    
    if quantity <= 0:
        execute_db('DELETE FROM cart WHERE id = ?', [item_id])
        flash('商品已移除', 'success')
    elif quantity > cart_item['stock']:
        flash('库存不足，最大可用数量为' + str(cart_item['stock']), 'error')
    else:
        execute_db('UPDATE cart SET quantity = ? WHERE id = ?', [quantity, item_id])
        flash('购物车已更新', 'success')
    
    return redirect(url_for('cart'))

@app.route('/cart/remove/<int:item_id>')
@login_required
def remove_from_cart(item_id):
    """从购物车移除商品"""
    # 验证购物车项属于当前用户
    cart_item = query_db('SELECT * FROM cart WHERE id = ? AND user_id = ?', 
                        [item_id, session['user_id']], one=True)
    if cart_item:
        execute_db('DELETE FROM cart WHERE id = ?', [item_id])
        flash('已从购物车移除', 'success')
    
    return redirect(url_for('cart'))

@app.route('/cart/clear', methods=['POST'])
@login_required
def clear_cart():
    """清空购物车"""
    execute_db('DELETE FROM cart WHERE user_id = ?', [session['user_id']])
    flash('购物车已清空', 'success')
    return redirect(url_for('cart'))

# ==================== 订单功能 ====================

@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    """结算页面"""
    if request.method == 'POST':
        address = request.form['address']
        
        if not address.strip():
            flash('请输入收货地址', 'error')
            return redirect(url_for('checkout'))
        
        # 获取购物车商品
        cart_items = query_db('''
            SELECT c.*, p.price, p.stock, p.name 
            FROM cart c 
            JOIN products p ON c.product_id = p.id 
            WHERE c.user_id = ?
        ''', [session['user_id']])
        
        if not cart_items:
            flash('购物车为空', 'error')
            return redirect(url_for('cart'))
        
        # 检查库存
        for item in cart_items:
            if item['quantity'] > item['stock']:
                flash(f'商品"{item["name"]}"库存不足，当前库存{item["stock"]}件', 'error')
                return redirect(url_for('cart'))
        
        # 计算总额
        total = sum(item['price'] * item['quantity'] for item in cart_items)
        
        # 创建订单
        execute_db('INSERT INTO orders (user_id, total, address) VALUES (?, ?, ?)',
                  [session['user_id'], total, address])
        
        # 获取订单ID
        order = query_db('SELECT id FROM orders WHERE user_id = ? ORDER BY id DESC LIMIT 1', 
                        [session['user_id']], one=True)
        
        # 添加订单项并更新库存
        for item in cart_items:
            execute_db('''
                INSERT INTO order_items (order_id, product_id, quantity, price) 
                VALUES (?, ?, ?, ?)
            ''', [order['id'], item['product_id'], item['quantity'], item['price']])
            
            # 更新商品库存
            execute_db('UPDATE products SET stock = stock - ? WHERE id = ?',
                      [item['quantity'], item['product_id']])
        
        # 清空购物车
        execute_db('DELETE FROM cart WHERE user_id = ?', [session['user_id']])
        
        flash(f'订单创建成功！订单号: #{order["id"]}', 'success')
        return redirect(url_for('order_detail', order_id=order['id']))
    
    # 显示结算表单
    cart_items = query_db('SELECT COUNT(*) as count FROM cart WHERE user_id = ?', 
                         [session['user_id']], one=True)
    
    if not cart_items or cart_items['count'] == 0:
        flash('购物车为空，无法结算', 'error')
        return redirect(url_for('cart'))
    
    template = '''
        <h1>结算</h1>
        <form method="post" style="max-width: 600px;">
            <div class="form-group">
                <label>收货地址:</label>
                <textarea name="address" class="form-control" rows="3" required placeholder="请输入详细的收货地址..."></textarea>
            </div>
            <div style="margin-top: 20px;">
                <button type="submit" class="btn btn-success" style="padding: 10px 20px; font-size: 1.1em;">提交订单</button>
                <a href="/cart" class="btn">返回购物车</a>
            </div>
        </form>
    '''
    return render_template(template, title='结算')

@app.route('/orders')
@login_required
def orders():
    """我的订单"""
    orders_list = query_db('SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC', 
                          [session['user_id']])
    
    template = '''
        <h1>我的订单</h1>
        {% if orders %}
        <table class="cart-table">
            <thead>
                <tr>
                    <th>订单号</th>
                    <th>总金额</th>
                    <th>状态</th>
                    <th>收货地址</th>
                    <th>下单时间</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>
                {% for order in orders %}
                <tr>
                    <td>#{{ order.id }}</td>
                    <td>￥{{ "%.2f"|format(order.total) }}</td>
                    <td>
                        <span class="order-status {{ order.status }}">
                            {% if order.status == 'pending' %}待处理
                            {% elif order.status == 'shipped' %}已发货
                            {% elif order.status == 'delivered' %}已完成
                            {% elif order.status == 'cancelled' %}已取消
                            {% else %}{{ order.status }}
                            {% endif %}
                        </span>
                    </td>
                    <td>{{ order.address[:30] }}{% if order.address|length > 30 %}...{% endif %}</td>
                    <td>{{ order.created_at[:16] }}</td>
                    <td>
                        <a href="/order/{{ order.id }}" class="btn">查看详情</a>
                    </td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
        {% else %}
        <p>暂无订单</p>
        <a href="/products" class="btn">去购物</a>
        {% endif %}
    '''
    return render_template(template, title='我的订单', orders=orders_list)

@app.route('/order/<int:order_id>')
@login_required
def order_detail(order_id):
    """订单详情"""
    # 验证订单所有权
    order = query_db('SELECT * FROM orders WHERE id = ? AND user_id = ?', 
                    [order_id, session['user_id']], one=True)
    
    if not order and not session.get('is_admin'):
        flash('订单不存在或无权访问', 'error')
        return redirect(url_for('orders'))
    
    if not order:
        order = query_db('SELECT * FROM orders WHERE id = ?', [order_id], one=True)
    
    if not order:
        flash('订单不存在', 'error')
        return redirect(url_for('orders'))
    
    items = query_db('''
        SELECT oi.*, p.name 
        FROM order_items oi 
        JOIN products p ON oi.product_id = p.id 
        WHERE oi.order_id = ?
    ''', [order_id])
    
    # 获取用户信息（管理员查看时）
    user_info = None
    if session.get('is_admin'):
        user_info = query_db('SELECT username, email FROM users WHERE id = ?', [order['user_id']], one=True)
    
    template = '''
        <h1>订单详情 #{{ order.id }}</h1>
        
        {% if user_info %}
        <div style="background: #f8f9fa; padding: 15px; margin-bottom: 20px; border-radius: 5px;">
            <p><strong>用户:</strong> {{ user_info.username }} ({{ user_info.email }})</p>
        </div>
        {% endif %}
        
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin-bottom: 30px;">
            <div style="background: #f8f9fa; padding: 15px; border-radius: 5px;">
                <h3>订单信息</h3>
                <p><strong>订单号:</strong> #{{ order.id }}</p>
                <p><strong>总金额:</strong> ￥{{ "%.2f"|format(order.total) }}</p>
                <p><strong>状态:</strong> 
                    <span class="order-status {{ order.status }}">
                        {% if order.status == 'pending' %}待处理
                        {% elif order.status == 'shipped' %}已发货
                        {% elif order.status == 'delivered' %}已完成
                        {% elif order.status == 'cancelled' %}已取消
                        {% else %}{{ order.status }}
                        {% endif %}
                    </span>
                </p>
                <p><strong>下单时间:</strong> {{ order.created_at }}</p>
            </div>
            <div style="background: #f8f9fa; padding: 15px; border-radius: 5px;">
                <h3>收货信息</h3>
                <p><strong>收货地址:</strong></p>
                <p style="white-space: pre-wrap;">{{ order.address }}</p>
            </div>
        </div>
        
        <h3>订单商品</h3>
        <table class="cart-table">
            <thead>
                <tr>
                    <th>商品</th>
                    <th>单价</th>
                    <th>数量</th>
                    <th>小计</th>
                </tr>
            </thead>
            <tbody>
                {% for item in items %}
                <tr>
                    <td>{{ item.name }}</td>
                    <td>￥{{ "%.2f"|format(item.price) }}</td>
                    <td>{{ item.quantity }}</td>
                    <td>￥{{ "%.2f"|format(item.price * item.quantity) }}</td>
                </tr>
                {% endfor %}
                <tr>
                    <td colspan="3" style="text-align: right;"><strong>总计:</strong></td>
                    <td><strong>￥{{ "%.2f"|format(order.total) }}</strong></td>
                </tr>
            </tbody>
        </table>
        
        <div style="margin-top: 20px;">
            <a href="/orders" class="btn">返回订单列表</a>
            {% if session.get('is_admin') %}
            <a href="/admin/orders" class="btn">返回订单管理</a>
            {% endif %}
        </div>
    '''
    return render_template(template, title=f'订单 #{order_id}', order=order, items=items, user_info=user_info)

# ==================== 管理功能 ====================

@app.route('/admin')
@admin_required
def admin():
    """管理后台"""
    stats = query_db('''
        SELECT 
            (SELECT COUNT(*) FROM products) as product_count,
            (SELECT COUNT(*) FROM orders) as order_count,
            (SELECT COUNT(*) FROM users) as user_count,
            (SELECT SUM(total) FROM orders WHERE status != 'cancelled') as total_sales
    ''', one=True)
    
    recent_orders = query_db('SELECT * FROM orders ORDER BY id DESC LIMIT 10')
    
    template = '''
        <h1>管理后台</h1>
        
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin: 20px 0;">
            <div class="product-card">
                <h3>商品总数</h3>
                <p style="font-size: 2em;">{{ stats.product_count }}</p>
            </div>
            <div class="product-card">
                <h3>订单总数</h3>
                <p style="font-size: 2em;">{{ stats.order_count }}</p>
            </div>
            <div class="product-card">
                <h3>用户总数</h3>
                <p style="font-size: 2em;">{{ stats.user_count }}</p>
            </div>
            <div class="product-card">
                <h3>总销售额</h3>
                <p style="font-size: 2em;">￥{{ "%.2f"|format(stats.total_sales or 0) }}</p>
            </div>
        </div>
        
        <div style="margin-top: 40px;">
            <h3>最近订单</h3>
            {% if recent_orders %}
            <table class="cart-table">
                <thead>
                    <tr>
                        <th>订单号</th>
                        <th>用户</th>
                        <th>金额</th>
                        <th>状态</th>
                        <th>下单时间</th>
                        
                    </tr>
                </thead>
                <tbody>
                    {% for order in recent_orders %}
                    <tr>
                        <td>#{{ order.id }}</td>
                        <td>
                            {% set user = query_db('SELECT username, email FROM users WHERE id = ?', [order.user_id], one=True) %}
                            {{ user.username if user else 'N/A' }}
                        </td>
                        <td>￥{{ "%.2f"|format(order.total) }}</td>
                        <td>
                            <span class="order-status {{ order.status }}">
                                {% if order.status == 'pending' %}待处理
                                {% elif order.status == 'shipped' %}已发货
                                {% elif order.status == 'delivered' %}已完成
                                {% elif order.status == 'cancelled' %}已取消
                                {% else %}{{ order.status }}
                                {% endif %}
                            </span>
                        </td>
                        <td>{{ order.created_at[:16] }}</td>
                       
                    </tr>
                    {% endfor %}
                </tbody>
            </table>
            {% else %}
            <p>暂无订单</p>
            {% endif %}
        </div>
        
        <div style="margin-top: 40px;">
            <h3>管理功能</h3>
            <div style="display: flex; gap: 10px; flex-wrap: wrap;">
                <a href="/admin/products" class="btn">商品管理</a>
                <a href="/admin/orders" class="btn">订单管理</a>
                <a href="/admin/product/add" class="btn btn-success">添加商品</a>
            </div>
        </div>
    '''
    return render_template(template, title='管理后台', stats=stats, recent_orders=recent_orders, query_db=query_db)

@app.route('/admin/products')
@admin_required
def admin_products():
    """商品管理"""
    products_list = query_db('SELECT * FROM products ORDER BY id DESC')
    
    template = '''
        <h1>商品管理</h1>
        <div style="margin-bottom: 20px;">
            <a href="/admin/product/add" class="btn btn-success">添加商品</a>
            <a href="/admin" class="btn">返回管理后台</a>
        </div>
        
        {% if products %}
        <table class="cart-table">
            <thead>
                <tr>
                    <th>ID</th>
                    <th>名称</th>
                    <th>描述</th>
                    <th>价格</th>
                    <th>库存</th>
                    <th>分类</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>
                {% for product in products %}
                <tr>
                    <td>{{ product.id }}</td>
                    <td>{{ product.name }}</td>
                    <td>{{ product.description[:50] }}{% if product.description|length > 50 %}...{% endif %}</td>
                    <td>￥{{ "%.2f"|format(product.price) }}</td>
                    <td>{{ product.stock }}</td>
                    <td>{{ product.category }}</td>
                    <td>
                        <a href="/admin/product/edit/{{ product.id }}" class="btn">编辑</a>
                        <a href="/admin/product/delete/{{ product.id }}" class="btn btn-danger" onclick="return confirm('确定删除商品"{{ product.name }}"吗？')">删除</a>
                    </td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
        {% else %}
        <p>暂无商品</p>
        {% endif %}
    '''
    return render_template(template, title='商品管理', products=products_list)

@app.route('/admin/product/add', methods=['GET', 'POST'])
@admin_required
def add_product():
    """添加商品"""
    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        price = float(request.form['price'])
        stock = int(request.form['stock'])
        category = request.form['category']
        
        if not name or price <= 0:
            flash('请填写正确的商品信息', 'error')
            return redirect(url_for('add_product'))
        
        execute_db('''
            INSERT INTO products (name, description, price, stock, category) 
            VALUES (?, ?, ?, ?, ?)
        ''', [name, description, price, stock, category])
        
        flash('商品添加成功', 'success')
        return redirect(url_for('admin_products'))
    
    template = '''
        <h1>添加商品</h1>
        <form method="post" style="max-width: 600px;">
            <div class="form-group">
                <label>商品名称 *</label>
                <input type="text" name="name" class="form-control" required>
            </div>
            <div class="form-group">
                <label>描述</label>
                <textarea name="description" class="form-control" rows="3" placeholder="商品描述..."></textarea>
            </div>
            <div class="form-group">
                <label>价格 *</label>
                <input type="number" name="price" step="0.01" min="0.01" class="form-control" required>
            </div>
            <div class="form-group">
                <label>库存 *</label>
                <input type="number" name="stock" min="0" class="form-control" required value="0">
            </div>
            <div class="form-group">
                <label>分类</label>
                <input type="text" name="category" class="form-control" placeholder="例如: 电子产品, 服装, 食品等">
            </div>
            <div style="margin-top: 20px;">
                <button type="submit" class="btn btn-success">添加商品</button>
                <a href="/admin/products" class="btn">取消</a>
            </div>
        </form>
    '''
    return render_template(template, title='添加商品')

@app.route('/admin/product/edit/<int:product_id>', methods=['GET', 'POST'])
@admin_required
def edit_product(product_id):
    """编辑商品"""
    product = query_db('SELECT * FROM products WHERE id = ?', [product_id], one=True)
    
    if not product:
        flash('商品不存在', 'error')
        return redirect(url_for('admin_products'))
    
    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        price = float(request.form['price'])
        stock = int(request.form['stock'])
        category = request.form['category']
        
        if not name or price <= 0:
            flash('请填写正确的商品信息', 'error')
            return redirect(url_for('edit_product', product_id=product_id))
        
        execute_db('''
            UPDATE products 
            SET name = ?, description = ?, price = ?, stock = ?, category = ? 
            WHERE id = ?
        ''', [name, description, price, stock, category, product_id])
        
        flash('商品更新成功', 'success')
        return redirect(url_for('admin_products'))
    
    template = '''
        <h1>编辑商品</h1>
        <form method="post" style="max-width: 600px;">
            <div class="form-group">
                <label>商品名称 *</label>
                <input type="text" name="name" value="{{ product.name }}" class="form-control" required>
            </div>
            <div class="form-group">
                <label>描述</label>
                <textarea name="description" class="form-control" rows="3">{{ product.description }}</textarea>
            </div>
            <div class="form-group">
                <label>价格 *</label>
                <input type="number" name="price" step="0.01" min="0.01" value="{{ product.price }}" class="form-control" required>
            </div>
            <div class="form-group">
                <label>库存 *</label>
                <input type="number" name="stock" min="0" value="{{ product.stock }}" class="form-control" required>
            </div>
            <div class="form-group">
                <label>分类</label>
                <input type="text" name="category" value="{{ product.category or '' }}" class="form-control">
            </div>
            <div style="margin-top: 20px;">
                <button type="submit" class="btn btn-success">更新商品</button>
                <a href="/admin/products" class="btn">取消</a>
            </div>
        </form>
    '''
    return render_template(template, title='编辑商品', product=product)

@app.route('/admin/product/delete/<int:product_id>')
@admin_required
def delete_product(product_id):
    """删除商品"""
    product = query_db('SELECT name FROM products WHERE id = ?', [product_id], one=True)
    
    if product:
        # 检查是否有订单关联此商品
        order_items = query_db('SELECT COUNT(*) as count FROM order_items WHERE product_id = ?', [product_id], one=True)
        
        if order_items and order_items['count'] > 0:
            flash(f'商品"{product["name"]}"已有{order_items["count"]}个订单记录，无法删除', 'error')
        else:
            # 先删除购物车中的相关项
            execute_db('DELETE FROM cart WHERE product_id = ?', [product_id])
            # 再删除商品
            execute_db('DELETE FROM products WHERE id = ?', [product_id])
            flash(f'商品"{product["name"]}"已删除', 'success')
    
    return redirect(url_for('admin_products'))

@app.route('/admin/orders')
@admin_required
def admin_orders():
    """订单管理"""
    orders_list = query_db('SELECT * FROM orders ORDER BY id DESC')
    
    template = '''
        <h1>订单管理</h1>
        <div style="margin-bottom: 20px;">
            <a href="/admin" class="btn">返回管理后台</a>
        </div>
        
        {% if orders %}
        <table class="cart-table">
            <thead>
                <tr>
                    <th>订单号</th>
                    <th>用户</th>
                    <th>总金额</th>
                    <th>状态</th>
                    <th>收货地址</th>
                    <th>下单时间</th>
                    <th>操作</th>
                </tr>
            </thead>
            <tbody>
                {% for order in orders %}
                <tr>
                    <td>#{{ order.id }}</td>
                    <td>
                        {% set user = query_db('SELECT username, email FROM users WHERE id = ?', [order.user_id], one=True) %}
                        {{ user.username if user else 'N/A' }}
                    </td>
                    <td>￥{{ "%.2f"|format(order.total) }}</td>
                    <td>
                        <span class="order-status {{ order.status }}">
                            {% if order.status == 'pending' %}待处理
                            {% elif order.status == 'shipped' %}已发货
                            {% elif order.status == 'delivered' %}已完成
                            {% elif order.status == 'cancelled' %}已取消
                            {% else %}{{ order.status }}
                            {% endif %}
                        </span>
                    </td>
                    <td>{{ order.address[:30] }}{% if order.address|length > 30 %}...{% endif %}</td>
                    <td>{{ order.created_at[:16] }}</td>
                    <td>
                        <a href="/admin/order/{{ order.id }}" class="btn">查看</a>
                        <form action="/admin/order/update" method="post" style="display: inline;">
                            <input type="hidden" name="order_id" value="{{ order.id }}">
                            <select name="status" onchange="this.form.submit()" style="padding: 5px;">
                                <option value="pending" {% if order.status == 'pending' %}selected{% endif %}>待处理</option>
                                <option value="shipped" {% if order.status == 'shipped' %}selected{% endif %}>已发货</option>
                                <option value="delivered" {% if order.status == 'delivered' %}selected{% endif %}>已完成</option>
                                <option value="cancelled" {% if order.status == 'cancelled' %}selected{% endif %}>已取消</option>
                            </select>
                        </form>
                    </td>
                </tr>
                {% endfor %}
            </tbody>
        </table>
        {% else %}
        <p>暂无订单</p>
        {% endif %}
    '''
    return render_template(template, title='订单管理', orders=orders_list, query_db=query_db)

@app.route('/admin/order/update', methods=['POST'])
@admin_required
def update_order_status():
    """更新订单状态"""
    order_id = request.form['order_id']
    status = request.form['status']
    
    execute_db('UPDATE orders SET status = ? WHERE id = ?', [status, order_id])
    flash('订单状态已更新', 'success')
    return redirect(url_for('admin_orders'))

# ==================== 运行应用 ====================
if __name__ == '__main__':
    print("=" * 50)
    print("简单在线商店 - 单文件版本")
    print("访问地址: http://localhost:5000")
    print("管理员账户: admin / admin123")
    print("普通用户: 自行注册")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000)