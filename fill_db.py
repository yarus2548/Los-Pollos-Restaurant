from online_restaurant_db import Session, Menu

# Твоє Мексиканське Меню
DATA = [
    {
        "name": "Мексиканське Тако",
        "weight": "280",
        "ingredients": "Тортилья, яловичина, кукурудза, перець халапеньйо, соус сальса",
        "description": "Традиційна мексиканська закуска з гострим характером.",
        "price": 185,
        "file_name": "tako.jpg"  # Назви файл так само або зміни тут
    },
    {
        "name": "Мексиканська Шаурма",
        "weight": "400",
        "ingredients": "Курка, болгарський перець, квасоля, фірмовий гострий соус",
        "description": "Класика в новому прочитанні з додаванням пікантних спецій.",
        "price": 160,
        "file_name": "shaurma.jpg"
    },
    {
        "name": "Мексиканський Бекон",
        "weight": "250",
        "ingredients": "Хрусткий бекон, копчена паприка, перець чилі, мед",
        "description": "Незвичне поєднання солоного бекону та мексиканської гостроти.",
        "price": 145,
        "file_name": "bacon.jpg"
    },
    {
        "name": "Мексиканські Курячі Крильця",
        "weight": "350",
        "ingredients": "Курячі крильця, маринад адобо, лайм, зелена цибуля",
        "description": "Смажені до золотистої скоринки у вогняному маринаді.",
        "price": 195,
        "file_name": "wings.jpg"
    }
]


def fill_db():
    print("⏳ Заповнюю меню мексиканськими стравами...")
    with Session() as session:
        for item in DATA:
            # Перевірка на дублікати
            exists = session.query(Menu).filter_by(name=item["name"]).first()
            if not exists:
                new_dish = Menu(**item)
                session.add(new_dish)
                print(f"✅ Додано: {item['name']}")
            else:
                # Оновлюємо дані, якщо страва вже є (ціну чи інгредієнти)
                exists.price = item['price']
                exists.ingredients = item['ingredients']
                print(f"🔄 Оновлено: {item['name']}")

        session.commit()
    print("\n🚀 МЕКСИКАНСЬКА ФІЄСТА ГОТОВА! Перевіряй сайт.")


if __name__ == "__main__":
    fill_db()