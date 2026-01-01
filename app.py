import os  
import json  
import sqlite3  
import time  
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash  
from werkzeug.utils import secure_filename  
from werkzeug.security import generate_password_hash, check_password_hash  
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user  
  
# --- 新增：引入图像处理库 ---  
from PIL import Image, ImageFilter  
  
app = Flask(__name__)  
app.secret_key = 'your_secret_key_here'  
  
# 配置  
UPLOAD_FOLDER = 'static/uploads'  
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER  
app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024  
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}  
os.makedirs(UPLOAD_FOLDER, exist_ok=True)  
  
# Flask-Login 配置 (保持不变)  
login_manager = LoginManager()  
login_manager.init_app(app)  
login_manager.login_view = 'login'  
  
# --- 数据库与用户类 (保持不变) ---  
class User(UserMixin):  
    def __init__(self, id, username, password_hash):  
        self.id = id  
        self.username = username  
        self.password_hash = password_hash  
  
@login_manager.user_loader  
def load_user(user_id):  
    conn = sqlite3.connect('quiz.db')  
    c = conn.cursor()  
    c.execute('SELECT * FROM users WHERE id = ?', (user_id,))  
    user_data = c.fetchone()  
    conn.close()  
    if user_data:  
        return User(user_data[0], user_data[1], user_data[2])  
    return None  
  
def init_db():  
    conn = sqlite3.connect('quiz.db')  
    c = conn.cursor()  
    c.execute('''CREATE TABLE IF NOT EXISTS users  
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,   
                  username TEXT UNIQUE NOT NULL,   
                  password TEXT NOT NULL)''')  
    c.execute('''CREATE TABLE IF NOT EXISTS questions  
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,   
                  user_id INTEGER,  
                  images TEXT,   
                  result_images TEXT,  
                  answer TEXT,   
                  explanation TEXT,  
                  tags TEXT,  
                  is_public INTEGER DEFAULT 0,  
                  create_time INTEGER)''')  
    conn.commit()  
    conn.close()  
  
init_db()  
  
# --- 工具函数 ---  
def allowed_file(filename):  
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS  
  
# --- 新增：处理模糊图片的函数 ---  
def process_blur_image(file_storage, mask_x_percent):  
    """  
    输入：文件对象，遮挡起始位置百分比(0-100)  
    输出：(模糊后的文件名, 原始文件名)  
    """  
    filename = secure_filename(file_storage.filename)  
    timestamp = str(int(time.time()*1000))  
      
    original_name = timestamp + "_orig_" + filename  
    blurred_name = timestamp + "_blur_" + filename  
      
    original_path = os.path.join(app.config['UPLOAD_FOLDER'], original_name)  
    blurred_path = os.path.join(app.config['UPLOAD_FOLDER'], blurred_name)  
  
    # 1. 保存原图  
    file_storage.save(original_path)  
  
    # 2. 生成模糊图  
    try:  
        img = Image.open(original_path)  
        # 计算遮挡区域  
        width, height = img.size  
        start_x = int(width * (float(mask_x_percent) / 100))  
          
        # 截取右侧部分  
        box = (start_x, 0, width, height)  
        region = img.crop(box)  
          
        # 对右侧部分进行强力高斯模糊  
        # radius越大越模糊，分时图建议设大一点  
        blurred_region = region.filter(ImageFilter.GaussianBlur(radius=20))  
          
        # 将模糊部分贴回去  
        img.paste(blurred_region, box)  
        img.save(blurred_path)  
          
        return blurred_name, original_name  
    except Exception as e:  
        print(f"图片处理出错: {e}")  
        return None, original_name  
  
def save_files(files):  
    saved_list = []  
    for file in files:  
        if file and allowed_file(file.filename):  
            filename = secure_filename(file.filename)  
            filename = str(int(time.time()*1000)) + "_" + filename  
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))  
            saved_list.append(filename)  
    return saved_list  
  
# --- 路由部分 ---  
# 注册、登录、注销、Index、Check_Answer 路由保持不变，直接复用 v3.0 代码即可  
# 只有 /admin 需要修改逻辑  
  
@app.route('/register', methods=['GET', 'POST'])  
def register():  
    # ... (保持 v3.0 代码不变)  
    if request.method == 'POST':  
        username = request.form['username']  
        password = request.form['password']  
        conn = sqlite3.connect('quiz.db')  
        c = conn.cursor()  
        c.execute('SELECT id FROM users WHERE username = ?', (username,))  
        if c.fetchone():  
            flash('用户名已存在')  
            return redirect(url_for('register'))  
        pw_hash = generate_password_hash(password)  
        c.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, pw_hash))  
        conn.commit()  
        conn.close()  
        flash('注册成功，请登录')  
        return redirect(url_for('login'))  
    return render_template('register.html')  
  
@app.route('/login', methods=['GET', 'POST'])  
def login():  
    # ... (保持 v3.0 代码不变)  
    if request.method == 'POST':  
        username = request.form['username']  
        password = request.form['password']  
        conn = sqlite3.connect('quiz.db')  
        c = conn.cursor()  
        c.execute('SELECT * FROM users WHERE username = ?', (username,))  
        user_data = c.fetchone()  
        conn.close()  
        if user_data and check_password_hash(user_data[2], password):  
            user = User(user_data[0], user_data[1], user_data[2])  
            login_user(user)  
            return redirect(url_for('index'))  
        else:  
            flash('用户名或密码错误')  
    return render_template('login.html')  
  
@app.route('/logout')  
@login_required  
def logout():  
    logout_user()  
    return redirect(url_for('index'))  
  
@app.route('/')  
def index():  
    # ... (保持 v3.0 代码不变)  
    mode = request.args.get('mode', 'all')   
    conn = sqlite3.connect('quiz.db')  
    c = conn.cursor()  
    query = ""  
    params = ()  
    if current_user.is_authenticated:  
        if mode == 'mine':  
            query = 'SELECT * FROM questions WHERE user_id = ? ORDER BY RANDOM() LIMIT 1'  
            params = (current_user.id,)  
        else:  
            query = 'SELECT * FROM questions WHERE is_public = 1 OR user_id = ? ORDER BY RANDOM() LIMIT 1'  
            params = (current_user.id,)  
    else:  
        query = 'SELECT * FROM questions WHERE is_public = 1 ORDER BY RANDOM() LIMIT 1'  
        params = ()  
    c.execute(query, params)  
    data = c.fetchone()  
    author_name = "未知"  
    if data:  
        c.execute('SELECT username FROM users WHERE id = ?', (data[1],))  
        u = c.fetchone()  
        if u: author_name = u[0]  
    conn.close()  
    if data:  
        question = {  
            'id': data[0],  
            'images': json.loads(data[2]),  
            'tags': data[6],  
            'author': author_name,  
            'is_mine': (current_user.is_authenticated and data[1] == current_user.id)  
        }  
        return render_template('index.html', question=question, mode=mode)  
    else:  
        return render_template('index.html', question=None, mode=mode)  
  
@app.route('/check_answer', methods=['POST'])  
def check_answer():  
    # ... (保持 v3.0 代码不变)  
    data = request.json  
    qid = data.get('id')  
    user_choice = data.get('choice')  
    conn = sqlite3.connect('quiz.db')  
    c = conn.cursor()  
    c.execute('SELECT answer, explanation, result_images FROM questions WHERE id = ?', (qid,))  
    result = c.fetchone()  
    conn.close()  
    if result:  
        return jsonify({  
            'correct': (user_choice == result[0]),  
            'real_answer': result[0],  
            'explanation': result[1],  
            'result_images': json.loads(result[2]) if result[2] else []  
        })  
    return jsonify({'error': 'Error'})  
  
# --- 核心修改：Admin 路由支持多图批量处理 ---  
@app.route('/admin', methods=['GET', 'POST'])  
@login_required  
def admin():  
    if request.method == 'POST':  
        answer = request.form.get('answer')  
        explanation = request.form.get('explanation')  
        tags = request.form.get('tags')  
        is_public = 1 if request.form.get('is_public') == 'on' else 0  
          
        # 获取文件列表  
        q_files = request.files.getlist('images')  
        r_files = request.files.getlist('result_images')  
          
        # 获取遮挡比例列表 (对应 q_files 的顺序)  
        # 前端会发送多个 name="mask_percentages" 的 input  
        mask_percentages = request.form.getlist('mask_percentages')  
          
        final_q_imgs = []  
        final_r_imgs = []  
  
        # 遍历处理每一张题目图  
        for i, file in enumerate(q_files):  
            if not file or file.filename == '':  
                continue  
              
            # 获取对应的遮挡比例，如果没有则默认为 0  
            mask_val = 0  
            if i < len(mask_percentages) and mask_percentages[i]:  
                try:  
                    mask_val = float(mask_percentages[i])  
                except:  
                    mask_val = 0  
              
            if mask_val > 0:  
                # 如果设置了遮挡：  
                # 1. 生成模糊图 -> 题目图  
                # 2. 原图 -> 结果验证图  
                blurred_name, original_name = process_blur_image(file, mask_val)  
                if blurred_name:  
                    final_q_imgs.append(blurred_name)  
                    final_r_imgs.append(original_name)  
                else:  
                    # 失败回退  
                    final_q_imgs.extend(save_files([file]))  
            else:  
                # 没有设置遮挡，直接存为题目图  
                final_q_imgs.extend(save_files([file]))  
  
        # 处理额外上传的结果图  
        final_r_imgs.extend(save_files(r_files))  
          
        if final_q_imgs:  
            conn = sqlite3.connect('quiz.db')  
            c = conn.cursor()  
            c.execute('''INSERT INTO questions   
                         (user_id, images, result_images, answer, explanation, tags, is_public, create_time)   
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',  
                      (current_user.id,   
                       json.dumps(final_q_imgs),   
                       json.dumps(final_r_imgs),   
                       answer, explanation, tags, is_public, int(time.time())))  
            conn.commit()  
            conn.close()  
            flash(f'成功录入 {len(final_q_imgs)} 张题目图！')  
            return redirect(url_for('admin'))  
              
    return render_template('admin.html')  

if __name__ == '__main__':  
    app.run(debug=True, port=5100, host='0.0.0.0')  

