from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_login import login_required, current_user, login_user, logout_user, LoginManager
from online_restaurant_db import Session, Users, Menu, Orders, Reservation
from datetime import datetime
import os
import secrets

app = Flask(__name__)

# --- КОНФІГУРАЦІЯ ---
app.config.update(
    SECRET_KEY=secrets.token_hex(16),
    UPLOAD_FOLDER='static/menu',
    MAX_CONTENT_LENGTH=16 * 1024 * 1024
)

# Створюємо папку для фото, якщо нема
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Кількість столів у ресторані
TABLE_NUM = {"1-2": 5, "3-4": 3, "4+": 2}


@login_manager.user_loader
def load_user(user_id):
    with Session() as session_db:
        return session_db.get(Users, int(user_id))


# --- ГОЛОВНА ТА АВТОРИЗАЦІЯ ---

@app.route('/')
@app.route('/home')
def home():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return render_template('home.html')


@app.route("/register", methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nickname = request.form.get('nickname')
        email = request.form.get('email')
        password = request.form.get('password')
        with Session() as cursor:
            if cursor.query(Users).filter((Users.email == email) | (Users.nickname == nickname)).first():
                flash('Користувач вже існує!', 'danger')
                return redirect(url_for('register'))
            new_user = Users(nickname=nickname, email=email)
            new_user.set_password(password)
            cursor.add(new_user)
            cursor.commit()
            login_user(new_user)
            flash("Реєстрація успішна!", "success")
            return redirect(url_for('home'))
    return render_template('register.html', csrf_token=session.get("csrf_token"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == 'POST':
        nickname = request.form.get('nickname')
        password = request.form.get('password')
        with Session() as cursor:
            user = cursor.query(Users).filter_by(nickname=nickname).first()
            if user and user.check_password(password):
                login_user(user)
                flash(f"Вітаємо, {user.nickname}!", "success")
                return redirect(url_for('home'))
            flash('Невірний нікнейм або пароль!', 'danger')
    return render_template('login.html', csrf_token=session.get("csrf_token"))


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("Ви вийшли з аккаунту", "info")
    return redirect(url_for('home'))


# --- МЕНЮ ТА КОШИК ---

@app.route('/menu')
def menu():
    with Session() as cursor:
        all_positions = cursor.query(Menu).filter_by(active=True).all()
    return render_template('menu.html', all_positions=all_positions)


@app.route('/menu/<name>')
def position(name):
    # Хотфікс: Замість сторінки деталей додаємо в кошик
    return redirect(url_for('add_to_cart', name=name))


@app.route('/add_to_cart/<name>')
def add_to_cart(name):
    basket = session.get('basket', {})
    basket[name] = basket.get(name, 0) + 1
    session['basket'] = basket
    session.modified = True
    flash(f'Додано: {name}', 'success')
    return redirect(url_for('menu'))


@app.route('/remove_from_cart/<name>')
@login_required
def remove_from_cart(name):
    basket = session.get('basket', {})
    if name in basket:
        if basket[name] > 1:
            basket[name] -= 1
        else:
            del basket[name]
        session['basket'] = basket
        session.modified = True
        flash(f'Видалено одну одиницю: {name}', 'info')
    return redirect(url_for('cart'))


@app.route('/cart')
@login_required
def cart():
    basket = session.get('basket', {})
    return render_template('create_order.html', basket=basket, csrf_token=session.get("csrf_token"))


@app.route('/create_order', methods=['POST'])
@login_required
def create_order():
    basket = session.get('basket', {})
    if not basket:
        flash("Кошик порожній!", "warning")
        return redirect(url_for('menu'))

    with Session() as cursor:
        new_order = Orders(
            user_id=current_user.id,
            order_time=datetime.now(),
            order_list=basket
        )
        cursor.add(new_order)
        cursor.commit()

    session.pop('basket', None)
    flash("Замовлення успішно оформлено!", "success")
    return redirect(url_for('profile'))


# --- БРОНЮВАННЯ ---

@app.route("/reservation", methods=["GET", "POST"])
@login_required
def reservation():
    if request.method == "POST":
        time_str = request.form.get("time_start")
        table_type = request.form.get("type_table")
        try:
            res_time = datetime.strptime(time_str, '%Y-%m-%dT%H:%M')
            with Session() as cursor:
                count = cursor.query(Reservation).filter_by(time_start=res_time, type_table=table_type).count()
                if count >= TABLE_NUM.get(table_type, 0):
                    flash("На цей час вільних столів немає", "danger")
                    return redirect(url_for('reservation'))

                new_res = Reservation(time_start=res_time, type_table=table_type, user_id=current_user.id)
                cursor.add(new_res)
                cursor.commit()
                flash("Стіл заброньовано!", "success")
                return redirect(url_for('my_reservations'))
        except:
            flash("Оберіть правильну дату та час", "danger")
    return render_template("reservation.html", csrf_token=session.get("csrf_token"))


@app.route("/my_reservations")
@login_required
def my_reservations():
    with Session() as cursor:
        reservations = cursor.query(Reservation).filter_by(user_id=current_user.id).all()
    return render_template("active_reservations.html", reservations=reservations)


@app.route('/edit_reservation/<int:reservation_id>')
@login_required
def edit_reservation(reservation_id):
    flash("Редагування тимчасово недоступне.", "info")
    return redirect(url_for('my_reservations'))


# --- ПРОФІЛЬ ---

@app.route('/profile')
@login_required
def profile():
    with Session() as cursor:
        orders = cursor.query(Orders).filter_by(user_id=current_user.id).all()
    return render_template('profile.html', user=current_user, orders=orders)


@app.route('/cancel_order/<int:order_id>', methods=['POST'])
@login_required
def cancel_order(order_id):
    with Session() as cursor:
        # Шукаємо замовлення
        order = cursor.query(Orders).get(order_id)

        # Перевірка: чи замовлення існує і чи воно належить саме цьому користувачу
        if order and order.user_id == current_user.id:
            cursor.delete(order)
            cursor.commit()
            flash("Замовлення успішно скасовано.", "success")
        else:
            flash("Ви не можете видалити це замовлення.", "danger")

    return redirect(url_for('profile'))


# --- АДМІН-ПАНЕЛЬ ---

@app.route('/admin_panel')
@login_required
def admin_panel():
    if current_user.nickname != 'Admin':
        flash("Доступ заборонено!", "danger")
        return redirect(url_for('home'))
    return render_template('admin_panel.html')


@app.route('/reservations_check')
@login_required
def reservations_check():
    if current_user.nickname != 'Admin': return redirect(url_for('home'))
    with Session() as cursor:
        all_res = cursor.query(Reservation).all()
    return render_template('reservations_check.html', reservations=all_res, csrf_token=session.get("csrf_token"))


@app.route('/delete_reservation_admin/<int:res_id>', methods=['POST'])
@login_required
def delete_reservation_admin(res_id):
    if current_user.nickname != 'Admin': return redirect(url_for('home'))
    with Session() as cursor:
        res = cursor.query(Reservation).get(res_id)
        if res:
            cursor.delete(res)
            cursor.commit()
            flash("Бронювання видалено", "success")
    return redirect(url_for('reservations_check'))


@app.route('/orders_check')
@login_required
def orders_check():
    if current_user.nickname != 'Admin': return redirect(url_for('home'))
    with Session() as cursor:
        all_orders = cursor.query(Orders).order_by(Orders.order_time.desc()).all()
    return render_template('orders_check.html', orders=all_orders, csrf_token=session.get("csrf_token"))


@app.route('/delete_order/<int:order_id>', methods=['POST'])
@login_required
def delete_order(order_id):
    if current_user.nickname != 'Admin': return redirect(url_for('home'))
    with Session() as cursor:
        order = cursor.query(Orders).get(order_id)
        if order:
            cursor.delete(order)
            cursor.commit()
            flash("Замовлення видалено/виконано", "success")
    return redirect(url_for('orders_check'))


@app.route('/add_position', methods=['GET', 'POST'])
@login_required
def add_position():
    if current_user.nickname != 'Admin': return redirect(url_for('home'))
    if request.method == 'POST':
        with Session() as cursor:
            new_item = Menu(
                name=request.form['name'],
                weight=request.form['weight'],
                ingredients=request.form['ingredients'],
                description=request.form['description'],
                price=int(request.form['price']),
                file_name=request.form.get('file_name', 'default.jpg')
            )
            cursor.add(new_item)
            cursor.commit()
        flash('Додано!', 'success')
        return redirect(url_for('menu'))
    return render_template('add_position.html', csrf_token=session.get("csrf_token"))


@app.route('/menu_check', methods=['GET', 'POST'])
@login_required
def menu_check():
    if current_user.nickname != 'Admin': return redirect(url_for('home'))
    with Session() as cursor:
        if request.method == 'POST':
            pos_id = request.form.get('pos_id')
            item = cursor.query(Menu).get(int(pos_id))
            if item:
                if 'delete_position' in request.form:
                    cursor.delete(item)
                elif 'change_status' in request.form:
                    item.active = not item.active
                cursor.commit()
        all_positions = cursor.query(Menu).all()
    return render_template('check_menu.html', all_positions=all_positions, csrf_token=session.get("csrf_token"))


@app.route('/all_users')
@login_required
def all_users():
    if current_user.nickname != 'Admin': return redirect(url_for('home'))
    with Session() as cursor:
        users = cursor.query(Users).all()
    return render_template('all_users.html', all_users=users)


if __name__ == '__main__':
    app.run(debug=True)
