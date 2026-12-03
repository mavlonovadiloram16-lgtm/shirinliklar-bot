# Shirinliklar — Telegram buyurtma boti

O‘zbek tilidagi pishiriq va shirinliklar do‘koni uchun Telegram bot. Python, aiogram 3, FastAPI va SQLite asosida ishlaydi. Render’da webhook orqali, kompyuterda esa polling orqali ishga tushirish mumkin.

## Imkoniyatlar

### Mijozlar
- `/start` orqali boshlash va qulay menyu.
- Kategoriyalar bo‘yicha katalog ko‘rish.
- Mahsulot nomi yoki kategoriyasi bo‘yicha qidirish.
- Mahsulot rasmi, tavsifi va narxini ko‘rish.
- Savatga qo‘shish, miqdorni oshirish/kamaytirish va mahsulotni olib tashlash.
- Telefon raqamini Telegram kontakt tugmasi bilan yoki qo‘lda yuborish.
- Yetkazib berish yoki do‘kondan olib ketishni tanlash.
- Manzil, to‘lov usuli va izoh kiritish.
- Buyurtmani tasdiqlash va oldingi buyurtmalar holatini ko‘rish.
- Do‘kon bilan aloqa ma’lumotini ko‘rish.

### Administrator
- `/admin` orqali admin paneliga kirish.
- Pishiriq nomi, kategoriya, tavsif, narx va ixtiyoriy rasm bilan mahsulot qo‘shish.
- Mahsulotni katalogdan yashirish yoki qayta sotuvga chiqarish.
- Mahsulot narxini o‘zgartirish (admin uchun alohida `edit_price` holati bilan).
- Buyurtmalarni ko‘rish va holatini o‘zgartirish: qabul qilindi, tayyorlanmoqda, yetkazilmoqda, bajarildi yoki bekor qilindi.
- Buyurtma holati o‘zgarganda mijozga xabar yuborish.
- Mijozlar, mahsulotlar va buyurtmalar bo‘yicha sodda statistika.
- Botdan foydalangan mijozlarga matnli xabar yuborish.

## 1. Telegram bot yaratish

1. Telegram’da [@BotFather](https://t.me/BotFather) ni oching.
2. `/newbot` buyrug‘ini yuboring va bot nomi hamda username tanlang.
3. BotFather bergan tokenni xavfsiz joyda saqlang. Uni GitHub’ga yoki ochiq chatga joylamang.
4. Botga Telegram akkauntingizdan `/start` yuboring. Keyin `/whoami` buyrug‘i bilan Telegram ID raqamingizni oling. Shu ID admin sifatida sozlanadi.

## 2. Kompyuterda sinab ko‘rish

Lokal ishlatish uchun Python 3.11 yoki undan yangiroq versiya tavsiya qilinadi. Render muhiti uchun `.python-version` faylida Python 3.14.10 belgilangan; aiogram 3.25.0 ushbu versiyani qo‘llab-quvvatlaydi.

```bash
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\activate
```

macOS/Linux:

```bash
source .venv/bin/activate
```

Kutubxonalarni o‘rnating:

```bash
pip install -r requirements.txt
```

`.env.example` faylidan nusxa olib `.env` deb nomlang va quyidagilarni to‘ldiring:

```env
BOT_TOKEN=BotFather_bergan_token
ADMIN_IDS=telegram_id_raqamingiz
SHOP_NAME=Shirinliklar
SHOP_PHONE=+998901234567
DELIVERY_FEE=0
DATABASE_PATH=shop.sqlite3
```

Botni lokal kompyuterda ishga tushiring:

```bash
python polling.py
```

Endi Telegram’da botga `/start` yuboring. Admin akkauntidan `/admin` ni ochib, mahsulotlarni kiriting.

> Lokal polling va Render webhook rejimini bir vaqtda bitta bot tokenida ishlatmang. Lokal test boshlanishida kod eski webhook’ni o‘chiradi.

## 3. GitHub’ga joylash

1. GitHub’da yangi repository yarating, masalan `shirinliklar-telegram-bot`.
2. Ushbu loyiha ichidagi fayllarni repository’ning asosiy (root) qismiga yuklang.
3. `.env` faylini yuklamang. `.gitignore` uni Git’dan chiqarib qo‘yadi.
4. `render.yaml`, `requirements.txt`, `main.py` va qolgan Python fayllari repository root qismida turganini tekshiring.

Git orqali yuklashni istasangiz:

```bash
git init
git add .
git commit -m "Add Shirinliklar Telegram bot"
git branch -M main
git remote add origin https://github.com/USERNAME/shirinliklar-telegram-bot.git
git push -u origin main
```

`USERNAME` va repository nomini o‘zingiznikiga almashtiring.

## 4. Render’ga joylash

Loyihada `render.yaml` mavjud. U Render Blueprint orqali Web Service, `/health` health-check manzili va `/var/data` doimiy diskini sozlaydi.

1. [Render Dashboard](https://dashboard.render.com/) ga kiring va GitHub hisobingizni ulang.
2. **New → Blueprint** ni tanlab, GitHub’dagi repository’ni ko‘rsating.
3. Render `render.yaml` faylini aniqlaydi. So‘ralganda `BOT_TOKEN` va `ADMIN_IDS` qiymatlarini kiriting.
4. Blueprint’ni deploy qiling.
5. Deploy tugagach, Render loglarida webhook sozlangani haqida xabar borligini tekshiring.
6. Telegram’da botga `/start` yuboring.

Render sozlamalari:
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
- Health check: `/health`
- Ma’lumotlar bazasi: `/var/data/shop.sqlite3`

`RENDER_EXTERNAL_URL` Render tomonidan avtomatik beriladi; kod shu manzildan Telegram webhook URL’ini tuzadi. Kerak bo‘lsa, Render Environment bo‘limida `SHOP_NAME`, `SHOP_PHONE`, `DELIVERY_FEE` qiymatlarini o‘zgartiring.

### Render’da ma’lumotlarni saqlash haqida

Render’ning odatiy fayl tizimi vaqtinchalik. Shu sababli loyiha `render.yaml` ichida `/var/data` ga persistent disk ulaydi. Render hujjatlariga ko‘ra persistent disk pullik Web Service/Worker’larda mavjud; `render.yaml` ataylab pullik kichik instance rejasini tanlaydi. Bepul rejada diskni olib tashlasangiz, SQLite bazasidagi mijozlar, mahsulotlar va buyurtmalar deploy yoki restartdan keyin yo‘qolishi mumkin. Joriy narx va reja shartlarini Render dashboard’da tekshiring.

## 5. Botni ishlatish

1. Render deploy muvaffaqiyatli bo‘lgach, admin Telegram akkauntidan botga `/admin` yuboring.
2. **Mahsulot qo‘shish** tugmasini bosing.
3. Ketma-ket nom, kategoriya, tavsif, narx va rasm yuboring. Rasm bo‘lmasa `-` yuboring.
4. **Mahsulotlarni boshqarish** bo‘limidan mahsulotni katalogdan yashirishingiz yoki qayta faollashtirishingiz mumkin.
5. Mijoz buyurtma yuborganda adminlarga buyurtma tafsilotlari keladi.

## Muhim eslatmalar

- `ADMIN_IDS` ga faqat ishonchli adminlarning raqamli Telegram ID qiymatlarini kiriting. Bir nechta admin bo‘lsa, vergul bilan ajrating: `111111111,222222222`.
- Karta orqali to‘lov hozircha avtomatik yechilmaydi: mijoz “Karta (operator bilan kelishiladi)” ni tanlaydi, to‘lovni operator alohida kelishadi. Click/Payme yoki Telegram Payments integratsiyasi uchun tegishli merchant/token ma’lumotlari va alohida integratsiya kerak.
- Yetkazib berish narxi `DELIVERY_FEE` orqali belgilanadi. `0` bo‘lsa, yetkazib berish bepul deb hisoblanadi.
- Loyiha bitta Render instance’da ishlashi uchun mo‘ljallangan. SQLite va webhook bilan bir nechta instance’ga ko‘paytirib yubormang.
- Admin xabari yuborish funksiyasi faqat botda avval `/start` bosgan foydalanuvchilarga ishlaydi.
- Bu boshlang‘ich savdo boti. Ombor qoldig‘i, chegirma kuponlari, Click/Payme va kuryer xaritasi kabi maxsus biznes funksiyalari kiritilmagan.

## Testlar

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -q
```

`test_dispatcher_setup.py` Render logida chiqqan `ProductStates.edit_price` xatosi qayta paydo bo‘lmasligini ham tekshiradi.

## Fayllar

- `main.py` — Render uchun FastAPI webhook serveri.
- `polling.py` — lokal sinov uchun polling ishga tushirgichi.
- `bot_app.py` — Telegram buyruqlari, mijoz va admin amallari.
- `database.py` — SQLite ma’lumotlar bazasi.
- `keyboards.py` — Telegram tugmalari.
- `states.py` — buyurtma, mahsulot qo‘shish va narx tahrirlash bosqichlari.
- `config.py` — muhit o‘zgaruvchilari.
- `render.yaml` — Render Blueprint sozlamalari.
