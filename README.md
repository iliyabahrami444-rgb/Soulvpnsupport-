# Soul VPN Support — MVP

سامانه پشتیبانی مستقل برای ربات `@P_soulvpnsupportbot` شامل:
- ربات تلگرام با دکمه ورود به Mini App
- پنل مشتری برای مشاهده سفارش‌ها و وضعیت اشتراک
- ثبت درخواست و گفت‌وگوی دوطرفه با اپراتور (به‌روزرسانی پیام‌ها هر ۵ ثانیه)
- پنل اپراتور برای جست‌وجوی مشتری، مشاهده گفت‌وگو، پاسخ، تغییر وضعیت تیکت و سفارش
- احراز هویت Mini App با اعتبارسنجی رسمی `initData` تلگرام

## 1) ساخت دیتابیس Supabase
1. یک پروژه Supabase بساز.
2. از بخش SQL Editor، محتوای `schema.sql` را کامل اجرا کن.
3. از Project Settings → API مقدار Project URL و `service_role` key را بردار. کلید service role محرمانه است.

## 2) انتشار سرور
این پروژه را به یک مخزن خصوصی GitHub منتقل کن و در Render یک Web Service از مخزن بساز (یا با Docker اجرا کن). مقادیر Environment را از `.env.example` تنظیم کن.
- `BOT_TOKEN`: توکن ربات جدید از BotFather
- `BOT_USERNAME`: `P_soulvpnsupportbot`
- `WEBHOOK_SECRET`: یک رشته تصادفی طولانی برای محافظت از webhook
- `PUBLIC_BASE_URL`: آدرس HTTPS سرویس Render
- `WEBAPP_URL`: همان آدرس + `/app`
- `SUPABASE_URL` و `SUPABASE_SERVICE_ROLE_KEY`
- `ADMIN_PASSWORD`: رمز قوی و طولانی برای پنل
- `ADMIN_TELEGRAM_IDS`: اختیاری؛ فعلاً رزرو شده برای محدودسازی اپراتورها

## 3) تنظیم Mini App در تلگرام
در BotFather برای ربات پشتیبانی، دامنه سرویس HTTPS را به‌عنوان دامنه Web App تنظیم کن (Menu Button / Web App، بسته به رابط فعلی BotFather). سپس آدرس `https://YOUR-SERVICE.onrender.com/app` را برای Mini App قرار بده.

## 4) ثبت webhook
بعد از بالا آمدن سرویس، یک بار این درخواست را بفرست:

```bash
curl -X POST https://YOUR-SERVICE.onrender.com/api/setup/webhook \
  -H 'Content-Type: application/json' \
  -d '{"password":"YOUR_ADMIN_PASSWORD"}'
```

یا با ابزار API مانند Postman همین endpoint را صدا بزن.

## 5) ورود به پنل اپراتور
آدرس `https://YOUR-SERVICE.onrender.com/admin` را باز کن و `ADMIN_PASSWORD` را وارد کن.

## ثبت سفارش‌ها
این نسخه سفارش‌ها را از جدول `orders` می‌خواند. برای اتصال به ربات فروش، باید پس از ثبت/تأیید سفارش در سیستم فروش، رکورد متناظر در این جدول درج شود. این اتصال عمداً بدون دسترسی به کد/دیتابیس ربات فروش ساخته نشده است؛ ربات پشتیبانی مستقل باقی می‌ماند.

## نکات امنیتی مهم
- توکن ربات و کلید Supabase service-role را هرگز در HTML، JavaScript، GitHub Pages یا چت قرار نده.
- فایل `.env` را commit نکن؛ فقط متغیرهای محیطی سرویس میزبانی.
- برای استفاده واقعی، رمز پنل را قوی انتخاب کن و دسترسی اپراتورها را محدود نگه دار.
- نسخه فعلی احراز هویت اپراتور را با یک رمز مشترک انجام می‌دهد؛ برای تیم بزرگ‌تر بهتر است حساب مستقل و نقش‌بندی اپراتورها اضافه شود.
- این MVP برای اطلاعات سفارش و پیام‌هاست؛ کانفیگ‌های VPN یا رمزهای سرویس را در پیام‌ها ذخیره نکن.
