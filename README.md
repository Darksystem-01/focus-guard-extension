# Tabs Test Focus Guard

Chrome, Brave va boshqa Chromium brauzerlari uchun ochiq kodli Manifest V3 kengaytma.
Kod foydalanuvchining brauzerida ishlaydi; hisob, server yoki telemetriya yo'q.

Bu Chrome/Brave kengaytmasi yoqilganda barcha HTTP va HTTPS sahifalarida
odatiy fokus va ko'rinish signallarini boshqaradi. `blur`, `focus`,
`visibilitychange`, `pageshow`, `pagehide`, `freeze` va `resume` hodisalari,
`document.hidden`, `document.visibilityState` va `document.hasFocus()`
ko'rsatkichlari qamraladi. Ichki freymlar ham qamraladi.

Bu barcha saytlarda kafolatli natija degani emas. Saytlar boshqa signallarni
ishlatishi mumkin. Ushbu qoida ayrim saytlarning oddiy funksiyalarini ham
o'zgartirishi mumkin; muammo bo'lsa OFF holatiga o'tkazing va sahifani
yangilang. Ikkinchi demo uchun uning maxsus sanagichi ham to'xtatiladi.
Kengaytma HTTP/HTTPS sahifalariga kirish ruxsatini so'raydi, chunki kod shu
sahifalarda va ularning freymlarida ishlaydi. Parollar, cookies yoki tarixni
o'qish uchun alohida API ishlatilmaydi.

Brauzer panelidagi kengaytma belgisini **chap tugma** bilan bosing. Ochilgan
oynadagi ON/OFF tugmasi holatni almashtiradi. Tanlov brauzerda saqlanadi va
barcha ochiq tab hamda freymlarga darhol uzatiladi. ON/OFF uchun tablarni
qayta yuklash talab qilinmaydi. Oynadagi ikkita tugma dastlabki demolarni ochadi.

O'rnatish: `chrome://extensions` yoki `brave://extensions` sahifasini oching,
**Developer mode** ni yoqing, **Load unpacked** ni bosing va shu papkani
tanlang. Keyin test sahifasini qayta yuklang. Olib tashlash uchun kengaytmani
Extensions sahifasida o'chiring.

Kengaytma har bir brauzerga alohida o'rnatiladi. Brave'da o'rnatilgan nusxa
Chrome'da avtomatik paydo bo'lmaydi. Popupda **Saytlarga ruxsat cheklangan**
chiqsa, **Barcha saytlarga ruxsat berish** tugmasini bosing va brauzer
so'rovini tasdiqlang. Agar brauzer so'rovni bermasa, Extensions → Focus Guard
→ Details → Site access → **On all sites** ni tanlang. Ruxsat berilgach,
allaqachon ochiq sahifalarni bir marta yangilang.

Firefox uchun background script mosligi qo'shilgan, lekin hozirgi paket
Firefox'da real sinovdan o'tmagan. Firefox'da vaqtinchalik o'rnatish
`about:debugging#/runtime/this-firefox` → Load Temporary Add-on →
`manifest.json` orqali bajariladi va brauzer qayta ochilganda takrorlash
kerak bo'ladi.

Avvalgi versiyasini shu papkadan yuklagan bo'lsangiz, `Extensions`
sahifasida kengaytma kartasidagi **Reload** tugmasini bir marta bosing.
1.3 yoki undan eski kod bilan allaqachon ochilgan tablarni shu yangilashdan
keyin **bir marta** qayta yuklang. Keyingi ON/OFF almashtirishlar hech bir
tabni qayta yuklamaydi.

Grafik Chromium sinovida haqiqiy tab almashtirishdan so'ng birinchi sahifada
oddiy holatda 1, ON holatida 0; ikkinchi sahifada 4→0; Tab Focus Detector
sahifasida ON holatida faqat "session start" qatori qoldi, tab almashishi
hodisasi yozilmadi; Daft Logic sahifasida qayd matni uzunligi 28→0 bo'ldi.
Steady Interview sahifasini bu muhitda tekshirib bo'lmadi (HTTP 403).
v1.4 sinovida bir tabda ON→OFF→ON almashtirgandan keyin ikkinchi ochiq tabda
ON holatida hisoblagich 0 da qoldi; OFF holatida yana sana boshladi. Bu
jarayonda tablar qayta yuklanmadi.

## Loyiha tarkibi

- `guard.js` — sahifaning MAIN muhitida fokus va ko'rinish signallarini boshqaradi.
- `bridge.js` — ON/OFF holatini brauzer xotirasidan barcha ochiq tab va freymlarga uzatadi.
- `manifest.json` — sahifa skriptlarini brauzer ishga tushishi bilan yuklaydi.
- `background.js` — eski dinamik skriptlarni olib tashlaydi va panel badge holatini yangilaydi.
- `popup.html`, `popup.css`, `popup.js` — ON/OFF boshqaruv oynasi.

v1.5 da sahifa skriptlari service worker ishga tushishini kutmaydi. Shu sabab
brauzer qayta ochilganda ham yangi HTTP/HTTPS sahifalarga avtomatik yuklanadi.
Avvalgi versiyadan yangilanganda `Extensions` sahifasida **Reload** ni bosing,
so'ng eski ochiq tablarni bir marta yangilang.

## Sinov

Linuxda `Xvfb`, Chromium va Python `websocket-client` kutubxonasi kerak.
Masalan, virtual muhitda `python -m pip install websocket-client`.

```bash
CHROME_BIN=/path/to/chromium python3 tests/test_focus_guard.py
CHROME_BIN=/path/to/chromium python3 tests/test_focus_guard_toggle.py
CHROME_BIN=/path/to/chromium python3 tests/test_focus_guard_restart.py
```

Birinchi skript demo sahifani kengaytmasiz va kengaytma bilan solishtiradi.
Ikkinchisi ON/OFF holatining bir nechta ochiq tabga qayta yuklashsiz yetishini
sinaydi. Uchinchisi brauzerni to'liq yopib qayta ochganda OFF holati saqlanishini
va keyin ON qilinganda yangi tab almashishi to'xtashini tekshiradi.
Sinovlar vaqtinchalik brauzer profilidan foydalanadi. Test saytlarining
o'zi o'zgarsa, natija ham o'zgarishi mumkin.
