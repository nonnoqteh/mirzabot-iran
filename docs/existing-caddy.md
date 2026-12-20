# اتصال به Caddy فعلی بدون تصاحب پورت

قبل از تغییر، از Caddyfile و Compose سایت قبلی در یک محل خصوصی نسخهٔ پشتیبان بگیرید. این راهنما برای Caddy داخل Docker با دامنهٔ جدا و دسترسی مستقیم به IP مراجعه‌کننده است.

۱. اگر شبکهٔ مناسبی دارید، نام آن و نام واقعی کانتینر Caddy را به نصب‌کننده بدهید. برای شبکهٔ اختصاصی:

```bash
docker network create mirza-edge
docker network connect mirza-edge YOUR_CADDY_CONTAINER
```

۲. برای ماندگاری بعد از بازسازی، در Compose **سایت قبلی** شبکهٔ جدید را به فهرست موجود سرویس Caddy اضافه کنید. نمونه فقط بخش مرتبط را نشان می‌دهد. نام سرویس و شبکه‌های قبلی را متناسب با سرور خود حفظ کنید.

```yaml
services:
  edge:
    networks: [frontend, mirza-edge]
networks:
  frontend: {}
  mirza-edge:
    external: true
```

در پروژهٔ سایت `docker compose config -q` را اجرا کنید. برای اعمال اتصال فعلی، دستور network connect کافی است. بازسازی سایت را به پنجرهٔ نگهداری موکول کنید. اگر نام کانتینر بعداً تغییر کند، مقدار فایل `/var/lib/mirza-ir/app/edge` را هم عوض کنید.

۳. پس از نصب، محتوای فایل زیر را یک‌بار به‌صورت بلوک مستقل در Caddyfile سایت اضافه کنید. دامنه نباید قبلاً جای دیگری تعریف شده باشد.

```bash
cat /var/lib/mirza-ir/Caddyfile
docker exec YOUR_CADDY_CONTAINER caddy validate --config /etc/caddy/Caddyfile &&
docker exec YOUR_CADDY_CONTAINER caddy reload --config /etc/caddy/Caddyfile
```

اگر فایل به‌صورت تکی bind-mount شده، با نوشتن در همان فایل و نه جابه‌جایی آن مطمئن شوید کانتینر نسخهٔ جدید را می‌بیند. در صورت خطا فقط بلوک تازه را بردارید یا بکاپ قبلی را برگردانید و validate و reload را تکرار کنید.

۴. پیش از publish آدرس `https://YOUR_DOMAIN/healthz` را بررسی کنید. این آدرس فقط پاسخ Caddy را می‌سنجد. برای ورودی واقعی ربات باید `/start` جواب بگیرد. اگر شبکهٔ Caddy دامنه را به PHP نمی‌رساند، عضویت دو کانتینر در شبکه و نبود نام تکراری mirza-ir-web را بررسی کنید.
