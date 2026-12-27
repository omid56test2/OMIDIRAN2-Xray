# pages.py - OMID-IRAN PANEL v1.2.5
# شامل: LOGIN_HTML, DASHBOARD_HTML
# (get_public_page_html به public_page.py منتقل شد)

# لوگوی OMID (به‌صورت base64 داخلی)
LOGO_B64 = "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"

# Central bilingual dictionary. Edit LANG_FA / LANG_EN below; injected into Login and Dashboard.
LANG_CENTER_JS = r"""/* ═══════════════════════════════════════════════════════════════════════
   OMID LANGUAGE CENTER · ENGLISH IS THE CANONICAL UI LANGUAGE
   The HTML/JS UI is authored in English. Persian is a runtime translation.
   IMPORTANT: Never translate already-translated DOM text. Each text node and
   UI attribute is anchored to its original English source string.
   ═══════════════════════════════════════════════════════════════════════ */
const OMID_EN_TO_FA = {"optional":"اختیاری","e.g.":"مثلاً","Test Connection":"تست اتصال","Save & Start":"ذخیره و روشن کردن","Stop Bot":"توقف ربات","comma separated: 123,456":"با کاما جدا کن: 123,456","To get your Admin ID, start":"برای دریافت Admin ID، توی ربات","on Telegram. If left empty, nobody can use the bot.":"رو استارت کن. اگه خالی بذاری، هیچ‌کس نمی‌تونه از ربات استفاده کنه.","(via @BotFather)":"(از @BotFather)","Checking...":"در حال بررسی...","Online & Running":"روشن و در حال کار","Stopped (token saved)":"متوقف (توکن ذخیره‌شده)","Enter the token":"توکن را وارد کنید","Testing...":"در حال تست...","Token is valid":"توکن معتبر است","Invalid token":"توکن نامعتبر است","Token is required":"توکن الزامی است","Enter at least one Admin ID":"حداقل یک Admin ID وارد کنید","Saving and starting bot...":"در حال ذخیره و روشن کردن ربات...","Bot started":"ربات روشن شد","Bot stopped":"ربات متوقف شد","Stopping...":"در حال توقف...","Stop the bot? (token will be saved)":"مطمئنی ربات رو متوقف کنم؟ (توکن ذخیره می‌مونه)","Failed to stop":"خطا در توقف","Delete":"حذف","UUID is generated randomly":"UUID به‌صورت تصادفی تولید می‌شود","Only registered UUIDs may connect":"فقط UUIDهای ثبت‌شده اجازه اتصال دارند","Random UUID · pick quota, expiry and protocol":"UUID تصادفی · سهمیه، انقضا و پروتکل را انتخاب کنید","Protocol cannot be changed after creation":"پروتکل پس از ساخت قابل تغییر نیست","Link copied":"لینک کپی شد","Sub link copied":"لینک ساب کپی شد","UUID copied":"UUID کپی شد","IP copied":"IP کپی شد","IP · Server Location":"IP · لوکیشن سرور","Activated ✓":"فعال شد ✓","Activated":"فعال شد","Deactivated":"غیرفعال شد","Error":"خطا","Usage reset ✓":"مصرف ریست شد ✓","Refreshed":"رفرش شد","Enter UUID":"UUID را وارد کنید","No changes to save":"تغییری برای ذخیره وجود ندارد","Group configurations saved ✓":"کانفیگ‌های گروه ذخیره شدند ✓","✓ Connected - Valid UUID":"✓ متصل - UUID معتبر","✗ Error - Invalid or inactive UUID":"✗ خطا - UUID نامعتبر یا غیرفعال","Copied":"کپی شد","Sign in to Control Center":"ورود به مرکز کنترل","SYSTEM ONLINE":"سیستم آنلاین","Test message...":"پیام تست...","Connected: ":"اتصال: ","Sent: ":"ارسال: ","Received ":"دریافت ","Closed (":"قطع (","Subscription":"سابسکریپشن","Session":"سشن","Disconnect":"قطع","Strong":"قوی","PANEL":"پنل","Help":"کمک","Copy":"کپی","Logout":"خروج","Refresh":"رفرش","Live":"زنده","Weak":"ضعیف","Active":"فعال","Usage":"مصرف","Version":"نسخه","Unit":"واحد","Sign In":"ورود","Group":"گروه","1 GB":"۱ GB","5 GB":"۵ GB","Connect":"اتصال","Send":"ارسال","of total":"از کل","Security":"امنیت","Night Mode":"تم شب","Distribution":"توزیع","Errors":"خطاها","SYSTEM":"سیستم","Title":"عنوان","Medium":"متوسط","Expired":"منقضی","All":"همه","10 GB":"۱۰ GB","50 GB":"۵۰ GB","7 days":"۷ روز","Online":"آنلاین","Uptime":"آپتایم","Cancel":"انصراف","Traffic":"ترافیک","Protected":"رمزدار","Password hash":"هش رمز","Edit":"ویرایش","Public":"پابلیک","Platform":"پلتفرم","Configurations":"کانفیگ‌ها","Copy IP":"کپی IP","0 groups":"۰ گروه","1 Mbps":"۱ Mbps","30 days":"۳۰ روز","5 Mbps":"۵ Mbps","500 MB":"۵۰۰ MB","90 days":"۹۰ روز","Connections":"اتصالات","Light Mode":"تم روشن","Settings":"تنظیمات","Dashboard":"داشبورد","Custom...":"دستی...","Inactive":"غیرفعال","Active v9":"فعال v9","Clear All":"لغو همه","Average":"میانگین","Unlimited":"نامحدود","Sign in to":"ورود به","Copy all":"کپی همه","GitHub":"گیت‌هاب","Note":"یادداشت","1 user":"۱ کاربر","10 Mbps":"۱۰ Mbps","2 users":"۲ کاربر","25 Mbps":"۲۵ Mbps","5 users":"۵ کاربر","Relative Load":"بار نسبی","Open":"باز کردن","Dark Mode":"تم تاریک","Deleted ✓":"حذف شد ✓","New Password":"رمز جدید","Password":"رمز عبور","Current Password":"رمز فعلی","Encryption":"رمزنگاری","Framework":"فریم‌ورک","Password strength":"قدرت رمز","Group Name":"نام گروه","Support":"پشتیبانی","Usage peak":"پیک مصرف","Copied ✓":"کپی شد ✓","Copy link":"کپی لینک","Very weak":"خیلی ضعیف","Reset usage":"ریست مصرف","Create Group":"ساخت گروه","Error Logs":"لاگ خطاها","Connection duration":"مدت اتصال","Protocols":"پروتکل‌ها","Support:":"پشتیبانی:","Total Traffic":"کل ترافیک","New Group":"گروه جدید","MB per hour":"MB در ساعت","Theme":"تم","Account Security":"امنیت حساب","selected":"انتخاب شده","Select All":"انتخاب همه","Storage":"ذخیره‌سازی","Subscriptions":"سابسکریپشن","Free For All":"رایگان برای همه","Username":"نام کاربری","Connection Port":"پورت اتصال","icon.":"کلیک کنید.","0 = Unlimited":"0 = نامحدود","Expiry date":"تاریخ انقضا","Creation failed":"خطا در ساخت","Create Configuration":"ساخت کانفیگ","Service Status":"وضعیت سرویس","Active Configs":"کانفیگ فعال","Lowest usage":"کمترین مصرف","Access Group":"گروه دسترسی","Close":"بستن","Save":"ذخیره","Active Connections":"اتصالات فعال","No description":"بدون توضیحات","Save failed":"خطا در ذخیره","Traffic Quota":"سهمیه ترافیک","Traffic used":"حجم مصرف‌شده","Days remaining":"روزهای باقی‌مانده","Quota usage":"مصرف سهمیه","Unlimited quota":"حجم نامحدود","Expired":"منقضی شده","Unknown":"نامشخص","Configuration ID":"شناسه کانفیگ","Enable/Disable":"فعال/غیرفعال","Connection List":"لیست اتصالات","Speed Limit":"محدودیت سرعت","Enter Group":"ورود به گروه","Default port":"پورت پیش‌فرض","Telegram Channel":"کانال تلگرام","Limited Config":"کانفیگ محدود","Access Control":"کنترل دسترسی","Copy subscription link":"کپی لینک ساب","Subscription Groups":"گروه‌های ساب","0 selected":"۰ انتخاب شده","● Active (443)":"● فعال (443)","Since startup":"از راه‌اندازی","Peak hour":"بالاترین ساعت","WebSocket Test":"تست WebSocket","Update failed":"خطا در ویرایش","Save Changes":"ذخیره تغییرات","CDN compatible":"سازگار با CDN","Active · 3 modes":"فعال · 3 mode","Activity Logs":"لاگ فعالیت‌ها","Link copied ✓":"لینک کپی شد ✓","IP Limit":"محدودیت آی‌پی","Hourly average":"میانگین ساعتی","All configurations":"همه کانفیگ‌ها","Edit Configuration":"ویرایش کانفیگ","Configuration Type":"نوع کانفیگ","Transport":"ترابرد","Lightweight & versatile":"سبک و همه‌منظوره","Compatible with clients":"سازگار با کلاینت‌ها","TLS · Password · lightweight":"TLS · رمزعبور · سبک","Stable & widely supported":"پایدار و شناخته‌شده","Highly CDN-compatible":"سازگاری بالا با CDN","Stream-based upload & download":"آپلود و دانلود جریان‌محور","Transport Protocol":"پروتکل انتقال","Configuration deleted":"کانفیگ حذف شد","Group deleted ✓":"گروه حذف شد ✓","— No group —":"— بدون گروه —","Unique IPs":"آی‌پی‌های یکتا","Lower latency":"تاخیر پایین‌تر","Confirm New Password":"تکرار رمز جدید","Signing in...":"در حال ورود...","Wrong password":"رمز اشتباه است","Waiting for connection...":"منتظر اتصال...","No errors":"هیچ خطایی نیست","Protocol default":"پیش‌فرض پروتکل","Language":"زبان","Delete this configuration?":"حذف این کانفیگ؟","Load failed":"خطا در بارگذاری","Configuration Summary":"خلاصه کانفیگ‌ها","Contact Channels":"راه‌های ارتباطی","Subscription link copied":"لینک ساب کپی شد","Custom ALPN":"مقدار دستی ALPN","New Username":"نام کاربری جدید","Hide link":"پنهان کردن لینک","Active configurations":"کانفیگ‌های فعال","Total traffic usage":"کل ترافیک مصرفی","Group created ✓":"گروه ساخته شد ✓","HttpOnly · 7 days":"HttpOnly · 7 روز","Last update:":"آخرین بروزرسانی:","Online · OMIDIRAN":"آنلاین · OMIDIRAN","Search configurations...":"جستجوی کانفیگ...","Group creation failed":"خطا در ساخت گروه","Loading...":"در حال بارگذاری...","Save Account Security":"ذخیره امنیت حساب","Traffic usage trend":"روند مصرف ترافیک","e.g. User Ali":"مثلاً: کاربر علی","Subscription group & expiry":"گروه ساب و انقضا","Hourly Traffic (MB)":"ترافیک ساعتی (MB)","Description (optional)":"توضیحات (اختیاری)","Contains a number · Number":"شامل عدد · Number","Active · strict":"فعال · سخت‌گیرانه","Manage Configurations":"مدیریت کانفیگ‌ها","Average connection duration":"میانگین مدت اتصال","Show configuration link":"نمایش لینک کانفیگ","No groups yet":"هنوز گروهی ندارید","Configuration created ✓":"کانفیگ ساخته شد ✓","Note (optional)":"یادداشت (اختیاری)","FA / EN · Bilingual":"FA / EN · دو زبانه","Public link copied":"لینک پابلیک کپی شد","No activity logs yet":"هنوز لاگی ثبت نشده","Configuration updated ✓":"کانفیگ ویرایش شد ✓","No configuration exists":"کانفیگی وجود ندارد","UUID of an active configuration":"UUID یک کانفیگ فعال","Search groups...":"جستجو در گروه‌ها...","Public subscription page password":"رمز صفحه پابلیک ساب","Current password is required":"رمز فعلی الزامی است","Quota (0 = Unlimited)":"سهمیه (0 = نامحدود)","Configuration enabled/disabled":"فعال/غیرفعال کانفیگ","Stable & general purpose":"پایدار و همه‌منظوره","● Optional · SHA-256":"● اختیاری · SHA-256","Strict UUID Auth":"UUID Auth سخت‌گیرانه","Realtime traffic total":"مجموع ترافیک لحظه‌ای","No active connections":"هیچ اتصال فعالی نیست","ALPN (blank = default)":"ALPN (خالی = پیش‌فرض)","Total Usage":"کل مصرف","Enter password":"رمز عبور را وارد کنید","Only when changing the password":"فقط در صورت تغییر رمز","No configuration to copy":"کانفیگی برای کپی نیست","Leave empty = no password":"خالی بگذارید = بدون رمز","NEW PASSWORD":"رمز جدید","Full subscription (admin)":"سابسکریپشن کامل (ادمین)","Group subscription links":"لینک سابسکریپشن گروه‌ها","Enter username":"نام کاربری را وارد کنید","No configurations yet":"هنوز کانفیگی وجود ندارد","Expiry (days) · 0 = unlimited":"انقضا (روز) · 0 = نامحدود","New passwords do not match":"تکرار رمز جدید یکسان نیست","Admin Account":"حساب مدیر","Public Page Password (optional)":"رمز صفحه پابلیک (اختیاری)","Your connection is encrypted":"اتصال شما رمزنگاری‌شده است","Based on megabytes per hour":"بر اساس مگابایت در هر ساعت","Minimum 4 characters · 4+ chars":"حداقل ۴ کاراکتر · 4+ chars","Single subscription (per configuration)":"سابسکریپشن تکی (هر کانفیگ)","Create New Group":"ساخت گروه جدید","Includes all active configurations.":"شامل تمام کانفیگ‌های فعال.","Speed Limit (0 = Unlimited)":"محدودیت سرعت (0 = نامحدود)","Auto-refresh every 5 seconds":"بروزرسانی خودکار هر ۵ ثانیه","Complete panel event history":"تاریخچه کامل رخدادهای پنل","Mixed case":"حروف بزرگ/کوچک","CURRENT PASSWORD":"رمز فعلی","Default Link (Unlimited)":"لینک پیش‌فرض (بدون محدودیت)","IP Limit (0 = Unlimited)":"محدودیت آی‌پی (0 = نامحدود)","Enter to save changes":"برای ذخیره تغییرات وارد کنید","Changes apply immediately":"تغییرات بلافاصله اعمال می‌شود","New password must be at least 4 characters":"رمز جدید باید حداقل ۴ کاراکتر باشد","Concurrent IP / user limit":"محدودیت آی‌پی / کاربر هم‌زمان","NEW USERNAME":"نام کاربری جدید","Live Connections":"اتصالات زنده","Manage panel login credentials":"اطلاعات ورود پنل را مدیریت کنید","Account updated successfully ✓":"اطلاعات حساب با موفقیت ذخیره شد ✓","CONFIRM PASSWORD":"تکرار رمز جدید","Save account information":"ذخیره اطلاعات حساب","Subscription links for v2ray apps":"لینک‌های اشتراک برای اپ‌های v2ray","Username cannot contain spaces":"نام کاربری نباید فاصله داشته باشد","Bandwidth usage analysis & monitoring":"تحلیل و مانیتورینگ مصرف پهنای باند","443 (TLS) · configurable per configuration":"443 (TLS) · قابل تغییر در هر کانفیگ","Empty = no change · minimum 4 characters":"خالی = بدون تغییر · حداقل ۴ کاراکتر","Delete this group? Configurations will not be deleted.":"حذف این گروه؟ کانفیگ‌ها حذف نمی‌شوند.","UUID (must exist in configurations)":"UUID (باید در کانفیگ‌ها وجود داشته باشد)","Username must be 3–32 characters":"نام کاربری باید بین ۳ تا ۳۲ کاراکتر باشد","Live IP and traffic monitoring for each connection":"مانیتورینگ زنده آی‌پی و ترافیک هر اتصال","Expiry (days from now, 0 = unchanged/unlimited)":"انقضا (روز از الان، 0 = بدون تغییر/نامحدود)","Copy all active links in this group":"تمام لینک‌های فعال این گروه را یک‌جا کپی کن","Copy all configurations":"کپی همه کانفیگ‌ها","Enter your credentials to access the control panel":"برای ورود به پنل مشخصات دسترسی خود را وارد کنید","Leave expiry at zero to keep the current expiry.":"برای حفظ انقضای فعلی، فیلد انقضا را صفر بگذارید.","Connections appear here as clients connect":"به محض اتصال کلاینت‌ها، اینجا نمایش داده می‌شوند","Create and manage configs with quota, expiry and groups":"ساخت و مدیریت کانفیگ با سهمیه، انقضا و گروه‌بندی","Create a dedicated public page for managing configurations":"یک صفحه پابلیک مجزا برای مدیریت کانفیگ‌ها بسازید","Manage panel username and password here":"نام کاربری و رمز عبور پنل را از همین‌جا مدیریت کنید","Each group has a separate public page with its own configurations":"هر گروه یک صفحه پابلیک مجزا با کانفیگ‌های خودش دارد","Select the configurations for this group":"کانفیگ‌هایی که می‌خواهید در این گروه باشند را انتخاب کنید","Each configuration has its own subscription URL. From the configuration card, click the":"هر کانفیگ URL سابسکریپشن مخصوص دارد. از کارت کانفیگ روی آیکون","Create a new group to organize configurations":"یک New Group / گروه جدید بسازید تا کانفیگ‌ها را دسته‌بندی کنید","This group is password protected. Enter the password to view its configurations.":"این گروه با رمز محافظت شده. برای دیدن کانفیگ‌ها رمز را وارد کنید.","This URL only works in the browser signed in to the panel (session cookie required).":"این آدرس فقط در مرورگری که به پنل وارد شده کار می‌کند (نیاز به کوکی سشن).","This group public page will be available through a unique internet link.":"صفحه پابلیک این گروه با یک لینک منحصر‌به‌فرد در اینترنت در دسترس خواهد بود.","Current password is required to change username or password. Existing sessions will be closed when saved.":"برای تغییر نام کاربری یا رمز، رمز فعلی الزامی است. با ذخیره تغییرات، نشست‌های قبلی بسته می‌شوند.","This diagnostic tests the VLESS + WebSocket endpoint only. Test VMess, Trojan and Shadowsocks with their generated client links.":"این ابزار فقط مسیر VLESS + WebSocket را آزمایش می‌کند. برای VMess، Trojan و Shadowsocks از لینک‌های تولیدشده‌ی هرکدام استفاده کنید.","Telegram Bot":"ربات تلگرام","Manage Telegram bot for remote panel control":"مدیریت ربات تلگرام برای کنترل پنل از راه دور","Status:":"وضعیت:","Random":"تصادفی","Short description for this group":"توضیح کوتاه درباره این گروه","Server IP":"IP سرور","Clear":"پاک کردن","New Configuration":"کانفیگ جدید","Connected IPs / limit":"آی‌پی‌های متصل / محدودیت","Default Link":"لینک پیش‌فرض","MB":"مگابایت","Bot:":"ربات:","Protocol":"پروتکل","Active User Profiles":"پروفایل‌های فعال کاربران","Default Client Link":"لینک کلاینت پیش‌فرض","New Protocols":"پروتکل‌های جدید","Legacy Transport":"انتقال قدیمی","Protected Inbound Profiles":"پروفایل‌های ورودی ثابت و محافظت‌شده","Four fixed WebSocket profiles · system managed · read only":"چهار پروفایل ثابت وب‌سوکت · مدیریت سیستمی · فقط خواندنی","These four profiles are pre-created and managed by the system. They cannot be created, renamed, edited, disabled or deleted here. Choose one or more of them when creating a user.":"این چهار پروفایل از قبل توسط سیستم ساخته و مدیریت می‌شوند. از این صفحه قابل ساخت، تغییرنام، ویرایش، غیرفعال‌سازی یا حذف نیستند. هنگام ساخت کاربر یک یا چند مورد را انتخاب کنید.","READ ONLY":"فقط خواندنی","Public host":"میزبان عمومی","Public port":"پورت عمومی","TLS SNI":"SNI گواهی TLS","Public WS path":"مسیر عمومی وب‌سوکت","Cipher method":"روش رمزنگاری","Client plugin":"افزونه کلاینت","Assigned users":"کاربران تخصیص‌یافته","Authentication":"احراز هویت","Encryption / credential mode":"حالت رمزنگاری / اعتبارنامه","Add another Inbound…":"افزودن Inbound دیگر…","Remove this Inbound profile from the user":"حذف این پروفایل Inbound از کاربر","Delete the user and all profiles":"حذف کاربر و تمام پروفایل‌ها","Loading the four built-in Inbounds…":"در حال بارگذاری چهار Inbound ثابت…","No built-in Inbounds are available yet.":"هنوز Inbound ثابت آماده نیست.","This is the UID shown in Xray statistics and the client profile name. The actual VLESS UUID, Trojan password or Shadowsocks password remains generated separately.":"این UID در آمار Xray و نام پروفایل کلاینت نمایش داده می‌شود. UUID یا رمز واقعی هر پروتکل همچنان جداگانه و خودکار تولید می‌شود.","Xray UID / statistics tag · e.g. telegram-12345-iran5090":"UID اکس‌ری / برچسب آمار · نمونه: telegram-12345-iran5090",
"VLESS · WS":"VLESS · وب‌سوکت",
"VMess · WS":"VMess · وب‌سوکت",
"Trojan · WS":"Trojan · وب‌سوکت",
"Shadowsocks · WS":"Shadowsocks · وب‌سوکت",
"Add User":"افزودن کاربر",
"Client Profiles":"پروفایل‌های کلاینت",
"This diagnostic tests the VLESS + WebSocket endpoint only. Test VMess, Trojan and Shadowsocks with their generated client links.":"این ابزار فقط مسیر VLESS + WebSocket را آزمایش می‌کند. برای VMess، Trojan و Shadowsocks از لینک‌های تولیدشده‌ی هرکدام استفاده کنید."
,
"Users":"کاربران",
"Accounts":"حساب‌ها",
"Traffic used / quota":"مصرف ترافیک / سهمیه",
"Active IPs / limit":"IP فعال / محدودیت",
"Inbound(s)":"اینباند",
"ACTIVE":"فعال",
"INACTIVE":"غیرفعال",
"Add another Inbound…":"افزودن Inbound دیگر…",
"Add Inbound":"افزودن Inbound",
"Subscription QR":"QR اشتراک",
"Copy one subscription for all profiles":"کپی اشتراک همه پروفایل‌ها",
"Copy subscription":"کپی اشتراک",
"Edit User":"ویرایش کاربر",
"Delete User":"حذف کاربر",
"User expiry":"انقضای کاربر",
"Unified User Subscriptions":"اشتراک یکپارچه کاربران",
"One URL per User":"یک لینک برای هر کاربر",
"WebSocket path:":"مسیر وب‌سوکت:",
"Traffic used / quota":"مصرف ترافیک / سهمیه",
"Set expiry to 0 for unlimited validity. Quota 0 means unlimited traffic.":"برای اعتبار نامحدود، انقضا را صفر بگذارید. سهمیه صفر به معنی ترافیک نامحدود است.",
"Inbound protocol, TLS, public path and port are system-managed. This editor changes the User account only.":"پروتکل، TLS، مسیر عمومی و پورت توسط سیستم مدیریت می‌شوند. این بخش فقط تنظیمات حساب کاربر را ویرایش می‌کند."
};
Object.assign(OMID_EN_TO_FA, {
  'Access denied':'دسترسی رد شد',
  'Connections':'اتصالات',
  'Connection':'اتصال',
  'seconds':'ثانیه',
  'minutes':'دقیقه',
  'hours':'ساعت',
  'errors':'خطا',
  'Error':'خطا',
  'OMID-IRAN PANEL · Login':'OMID-IRAN PANEL · ورود',
  'Inbounds':'اینباندها',
  'Users':'کاربران',
  'Add Inbound':'افزودن اینباند',
  'Inbound name':'نام اینباند',
  'Protocol & transport':'پروتکل و ترنسپورت',
  'Public port':'پورت عمومی',
  'uTLS fingerprint':'اثر انگشت uTLS',
  'Add User':'افزودن کاربر',
  'Email / username (optional · auto-generated if empty)':'ایمیل / نام کاربری (اختیاری · در صورت خالی بودن تصادفی ساخته می‌شود)',
  'Select an inbound':'انتخاب اینباند',
  'No inbounds yet':'هنوز اینباندی وجود ندارد',
  'No users yet':'هنوز کاربری وجود ندارد',
  'Shared relay':'مسیر رله مشترک',
  'Xray Core · private WS':'Xray Core · وب‌سوکت خصوصی',
  'Existing XHTTP adapter':'آداپتور فعلی XHTTP',
  'WebSocket profiles create private Xray Core listeners. XHTTP remains on the existing adapter. HTTPUpgrade and Telegram WEB need a separate ingress/relay implementation and are not enabled.':'پروفایل‌های وب‌سوکت Listener خصوصی Xray Core می‌سازند. XHTTP روی آداپتور فعلی باقی می‌ماند. HTTPUpgrade و Telegram WEB به پیاده‌سازی جداگانه‌ی ورودی و رله نیاز دارند و فعلاً فعال نیستند.'

});

Object.assign(OMID_EN_TO_FA,{
  "Assigned Inbounds":"اینباندهای اختصاص‌یافته",
  "Connection Profiles":"پروفایل‌های اتصال",
  "Select one or more protocols for this User. You can change them later.":"یک یا چند پروتکل را برای این کاربر انتخاب کنید. بعداً هم می‌توانید تغییرشان دهید.",
  "Multi-Inbound":"چنداینباندی",
  "User Identity":"مشخصات کاربر",
  "Credentials and subscription details":"اطلاعات دسترسی و اشتراک",
  "Username / Email":"نام کاربری / ایمیل",
  "Optional · generated automatically if empty":"اختیاری · در صورت خالی بودن خودکار ساخته می‌شود",
  "Client ID":"شناسه کلاینت",
  "Use any Xray custom ID (1–30 UTF-8 bytes) or a standard UUID. Leave empty to generate one automatically.":"هر شناسه دلخواه Xray با طول ۱ تا ۳۰ بایت یا UUID استاندارد وارد کنید. برای تولید خودکار، خالی بگذارید.",
  "1–30 UTF-8 bytes or a standard UUID. Leave empty to generate a new ID.":"۱ تا ۳۰ بایت UTF-8 یا UUID استاندارد. برای ساخت شناسه جدید، خالی بگذارید.",
  "Custom Client ID must contain between 1 and 30 UTF-8 bytes, or be a valid UUID.":"شناسه سفارشی باید بین ۱ تا ۳۰ بایت UTF-8 باشد یا یک UUID معتبر باشد.",
  "Client ID cannot contain control characters.":"شناسه کلاینت نمی‌تواند شامل نویسه‌های کنترلی باشد.",
  "This Client ID is already used by another User in one of the selected Inbounds.":"این شناسه کلاینت در یکی از اینباندهای انتخاب‌شده توسط کاربر دیگری استفاده شده است.",
  "Optional internal note":"یادداشت داخلی اختیاری",
  "Subscription Token":"توکن اشتراک",
  "Optional · e.g. OMIDIRAN":"اختیاری · مثلاً OMIDIRAN",
  "Account Limits":"محدودیت‌های حساب",
  "Set traffic, duration, device and speed limits":"حجم، مدت، تعداد دستگاه و سرعت را تنظیم کنید.",
  "Traffic Quota":"سهمیه ترافیک","Traffic used":"حجم مصرف‌شده","Days remaining":"روزهای باقی‌مانده","Quota usage":"مصرف سهمیه","Unlimited quota":"حجم نامحدود","Expired":"منقضی شده","Unknown":"نامشخص",
  "Expiry":"مدت اعتبار",
  "Concurrent IP Limit":"محدودیت IP هم‌زمان",
  "1 device":"۱ دستگاه",
  "2 devices":"۲ دستگاه",
  "5 devices":"۵ دستگاه",
  "This Client UUID is already used in the selected Inbound.":"این شناسه کلاینت قبلاً در اینباند انتخاب‌شده استفاده شده است.",
  "This Client UUID is already used by another User in one of the selected Inbounds.":"این شناسه کلاینت در یکی از اینباندهای انتخاب‌شده توسط کاربر دیگری استفاده شده است.",
  "Select All Inbounds":"انتخاب همه اینباندها",
  "Select the profiles this User should receive. At least one Inbound must remain assigned.":"اینباندهایی را که این کاربر باید دریافت کند انتخاب کنید. حداقل یک اینباند باید باقی بماند.",
  "ENABLED":"فعال",
  "DISABLED":"غیرفعال",
  "Disable User":"غیرفعال کردن کاربر",
  "Enable User":"فعال کردن کاربر",
  "Open subscription page":"باز کردن صفحه اشتراک",
  "Copy subscription URL":"کپی لینک اشتراک",
  "Subscription QR":"QR اشتراک",
  "Reset traffic":"ریست حجم",
  "User enabled ✓":"کاربر فعال شد ✓",
  "User disabled ✓":"کاربر غیرفعال شد ✓",
  "User traffic reset ✓":"حجم کاربر ریست شد ✓",
  "User and Inbounds updated ✓":"کاربر و اینباندها به‌روزرسانی شدند ✓",
  "Select at least one Inbound for this User.":"حداقل یک اینباند برای این کاربر انتخاب کنید.",
  "No built-in Inbounds are available.":"اینباند سیستمی در دسترس نیست.",
  "Could not add selected Inbounds":"افزودن اینباندهای انتخاب‌شده انجام نشد",
  "Could not remove an Inbound":"حذف اینباند انجام نشد"
});
const OMID_EXACT_FA={"Groups": "گروه‌ها", "Subscription Links": "لینک‌های اشتراک", "Logs": "لاگ‌ها", "Activity": "فعالیت", "Errors": "خطاها", "Overview": "نمای کلی", "Traffic Details": "جزئیات ترافیک", "Account & Security": "حساب و امنیت", "Server": "سرور", "Appearance": "ظاهر", "Diagnostics": "عیب‌یابی", "Visual Effects": "جلوه‌های بصری", "Full": "کامل", "Lite": "سبک", "Off": "خاموش", "All effects": "همه افکت‌ها", "No particles or motion": "بدون ذرات و حرکت", "Plain and fastest": "ساده و سریع‌ترین", "Server Resources": "منابع سرور", "CPU": "پردازنده", "RAM": "رم", "Disk": "دیسک", "Network": "شبکه", "YouTube Channel": "کانال یوتیوب", "Down": "دانلود", "Up": "آپلود", "Telegram": "تلگرام", "Controls the animated background, particles, glitch effects and the boot screen. Choose Lite or Off on slow phones. Saved on this device only.": "پس‌زمینه‌ی متحرک، ذرات، افکت گلیچ و صفحه‌ی بوت رو کنترل می‌کنه. روی گوشی‌های ضعیف «سبک» یا «خاموش» رو انتخاب کن. فقط روی همین دستگاه ذخیره می‌شه.", "Panel activity history and error log": "تاریخچه‌ی فعالیت پنل و لاگ خطاها", "Groups with their own public pages, and the subscription links for v2ray apps": "گروه‌هایی با صفحه‌ی عمومی جدا، و لینک‌های اشتراک برای برنامه‌های v2ray"};
const OMID_EN_RULES = Object.entries(OMID_EN_TO_FA)
  .sort((a,b)=>b[0].length-a[0].length);
const OMID_TEXT_SOURCE = new WeakMap();
const OMID_ATTR_SOURCE = new WeakMap();

function omidFaDigits(value){
  return String(value).replace(/\d/g,d=>'۰۱۲۳۴۵۶۷۸۹'[d]);
}
function omidPreserveOuterSpace(raw, core){
  const s=String(raw??'');
  const lead=(s.match(/^\s*/)||[''])[0];
  const trail=(s.match(/\s*$/)||[''])[0];
  return lead+core+trail;
}
function omidTranslateDynamic(core){
  let m;
  if((m=core.match(/^(\d+)\s+selected$/i))) return `${omidFaDigits(m[1])} انتخاب شده`;
  if((m=core.match(/^(\d+)\s+configurations$/i))) return `${omidFaDigits(m[1])} کانفیگ`;
  if((m=core.match(/^of\s+(\d+)\s+configurations$/i))) return `از کل ${omidFaDigits(m[1])} کانفیگ`;
  if((m=core.match(/^(\d+)\s+groups$/i))) return `${omidFaDigits(m[1])} گروه`;
  if((m=core.match(/^(\d+)\s+connections$/i))) return `${omidFaDigits(m[1])} اتصال`;
  if((m=core.match(/^(\d+)\s+errors$/i))) return `${omidFaDigits(m[1])} خطا`;
  if((m=core.match(/^(\d+)\s+seconds$/i))) return `${omidFaDigits(m[1])} ثانیه`;
  if((m=core.match(/^(\d+)\s+minutes$/i))) return `${omidFaDigits(m[1])} دقیقه`;
  if((m=core.match(/^(\d+)\s+hours$/i))) return `${omidFaDigits(m[1])} ساعت`;
  if((m=core.match(/^(\d+)\s+days remaining$/i))) return `${omidFaDigits(m[1])} روز مانده`;
  if((m=core.match(/^Last update:\s*(.*)$/i))) return `آخرین بروزرسانی: ${m[1]}`;
  if((m=core.match(/^Connected:\s*(.*)$/i))) return `اتصال: ${m[1]}`;
  if((m=core.match(/^Sent:\s*(.*)$/i))) return `ارسال: ${m[1]}`;
  if((m=core.match(/^Received\s+(.*)$/i))) return `دریافت ${m[1]}`;
  if((m=core.match(/^Closed \((.*)$/i))) return `قطع (${m[1]}`;
  if((m=core.match(/^\[(.+)\] (.+)$/s))) return `[${m[1]}] ${m[2]}`;
  return null;
}
function omidTranslateText(raw, lang){
  const s=String(raw??'');
  if(lang==='en' || !s.trim()) return s;
  const core=s.trim();
  if(Object.prototype.hasOwnProperty.call(OMID_EN_TO_FA,core)){
    return omidPreserveOuterSpace(s,OMID_EN_TO_FA[core]);
  }
  if(Object.prototype.hasOwnProperty.call(OMID_EXACT_FA,core)){
    return omidPreserveOuterSpace(s,OMID_EXACT_FA[core]);
  }
  const dynamic=omidTranslateDynamic(core);
  if(dynamic!==null) return omidPreserveOuterSpace(s,dynamic);

  // Safe phrase translation: only known English phrases are replaced, and
  // only against the immutable English source string stored for the node.
  let out=core;
  for(const [en,fa] of OMID_EN_RULES){
    if(out.includes(en)) out=out.split(en).join(fa);
  }
  return omidPreserveOuterSpace(s,out);
}
function omidRememberText(node){
  if(!OMID_TEXT_SOURCE.has(node)) OMID_TEXT_SOURCE.set(node,node.nodeValue);
  return OMID_TEXT_SOURCE.get(node);
}
function omidRememberAttr(el,attr){
  let rec=OMID_ATTR_SOURCE.get(el);
  if(!rec){rec={};OMID_ATTR_SOURCE.set(el,rec);}
  if(rec[attr]===undefined) rec[attr]=el.getAttribute(attr) || '';
  return rec[attr];
}
function omidApplyLanguage(root,lang){
  const target=root||document.body;
  if(!target) return;
  const walker=document.createTreeWalker(target,NodeFilter.SHOW_TEXT);
  const nodes=[];
  while(walker.nextNode()){
    const n=walker.currentNode;
    const p=n.parentElement;
    if(!p || !n.nodeValue || !n.nodeValue.trim()) continue;
    if(['SCRIPT','STYLE','NOSCRIPT','CODE','PRE'].includes(p.tagName)) continue;
    if(p.closest('[data-i18n-ignore="true"]')) continue;
    nodes.push(n);
  }
  for(const n of nodes){
    const source=omidRememberText(n);
    n.nodeValue=omidTranslateText(source,lang);
  }
  const attrs=['placeholder','title','aria-label'];
  target.querySelectorAll('input,button,select,textarea,[title],[aria-label]').forEach(el=>{
    for(const attr of attrs){
      if(!el.hasAttribute(attr)) continue;
      el.setAttribute(attr,omidTranslateText(omidRememberAttr(el,attr),lang));
    }
  });
  document.documentElement.lang=lang;
  document.documentElement.dir=lang==='en'?'ltr':'rtl';
}

let isDark = localStorage.getItem('omid-theme') !== 'light';
function applyTheme(dark){
  isDark=!!dark;
  document.documentElement.setAttribute('data-theme',isDark?'dark':'light');
  document.body.classList.toggle('theme-dark',isDark);
  document.body.classList.toggle('theme-light',!isDark);
  const icon=document.getElementById('theme-icon');
  const mobIcon=document.getElementById('theme-mob-icon');
  const label=document.getElementById('theme-label');
  if(icon) icon.className='ti '+(isDark?'ti-sun':'ti-moon');
  if(mobIcon) mobIcon.className='ti '+(isDark?'ti-sun':'ti-moon');
  if(label) label.textContent=isDark?'Light Mode':'Dark Mode';
  localStorage.setItem('omid-theme',isDark?'dark':'light');
}
function toggleTheme(){
  applyTheme(!isDark);
  setTimeout(function(){
    try{if(typeof ch1!=='undefined'&&ch1)ch1.resize();if(typeof ch2!=='undefined'&&ch2)ch2.resize();if(typeof ch3!=='undefined'&&ch3)ch3.resize();}catch(e){}
  },100);
}
let uiLang=localStorage.getItem('omid-lang')||'en';
let __langApplying=false;
let langObserver=null;
function applyUiLang(){
  if(__langApplying)return;
  __langApplying=true;
  try{
    const b=document.body;
    b.dataset.uiLang=uiLang;
    b.classList.toggle('ui-en',uiLang==='en');
    b.classList.toggle('ui-fa',uiLang==='fa');
    b.setAttribute('dir',uiLang==='en'?'ltr':'rtl');
    const btn=document.getElementById('lang-btn');
    const side=document.getElementById('side-lang-label');
    const mb=document.getElementById('lang-mob-btn');
    if(btn)btn.textContent=uiLang==='en'?'FA':'EN';
    if(side)side.textContent='FA / EN · Bilingual';
    if(mb)mb.textContent=uiLang==='en'?'FA':'EN';
    const tl=document.getElementById('theme-label');
    if(tl)tl.textContent=isDark?'Light Mode':'Dark Mode';
    const ipBadge=document.getElementById('server-ip-badge');
    const ipFlag=document.getElementById('server-ip-flag');
    if(ipBadge)ipBadge.title='Server IP';
    if(ipFlag)ipFlag.title='Server IP';
    omidApplyLanguage(document.body,uiLang);
    applyTheme(isDark);
  }finally{__langApplying=false;}
  setTimeout(function(){
    try{if(typeof ch1!=='undefined'&&ch1)ch1.resize();if(typeof ch2!=='undefined'&&ch2)ch2.resize();if(typeof ch3!=='undefined'&&ch3)ch3.resize();}catch(e){}
    try{if(typeof loadServerInfo==='function')loadServerInfo();}catch(e){}
  },100);
}
function toggleUiLang(){
  uiLang=uiLang==='en'?'fa':'en';
  localStorage.setItem('omid-lang',uiLang);
  applyUiLang();
}
applyTheme(isDark);
applyUiLang();
langObserver=new MutationObserver(()=>{
  if(__langApplying)return;
  clearTimeout(window.__langTimer);
  window.__langTimer=setTimeout(()=>omidApplyLanguage(document.body,uiLang),0);
});
langObserver.observe(document.body,{subtree:true,childList:true,characterData:false});
function toast(msg,type=''){
  const t=document.getElementById('toast');
  t.textContent=msg;t.className='toast show'+(type?' '+type:'');
  setTimeout(()=>t.classList.remove('show'),2400);
}
function fmtB(b){if(!b||b===0)return '0 B';if(b<1024)return b+' B';if(b<1024**2)return (b/1024).toFixed(1)+' KB';if(b<1024**3)return (b/1024**2).toFixed(2)+' MB';return (b/1024**3).toFixed(2)+' GB'}
function esc(s){return String(s||'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))}
function daysLeft(exp){if(!exp)return null;return Math.ceil((new Date(exp)-Date.now())/(864e5))}
function expChip(exp,expired){
  if(expired)return '<span class="exp-chip ec-exp"><i class="ti ti-calendar-x"></i> Expired</span>';
  if(!exp)return '<span class="exp-chip ec-inf"><i class="ti ti-infinity"></i> Unlimited</span>';
  const d=daysLeft(exp);
  if(d<=0)return '<span class="exp-chip ec-exp"><i class="ti ti-calendar-x"></i> Expired</span>';
  if(d<=3)return `<span class="exp-chip ec-warn"><i class="ti ti-alert-triangle"></i> ${d} days remaining</span>`;
  return `<span class="exp-chip ec-ok"><i class="ti ti-calendar-check"></i> ${d} days remaining</span>`;
}
function updateProtocolDistribution(profiles){
  if(!ch2||!ch2.data||!ch2.data.datasets||!ch2.data.datasets[0])return;
  const keys=['vless-ws','vmess-ws','trojan-ws','shadowsocks-ws'];
  ch2.data.labels=['VLESS · WS','VMess · WS','Trojan · WS','Shadowsocks · WS'];
  ch2.data.datasets[0].data=keys.map(key=>
    (profiles||[]).filter(profile=>String(profile.protocol||'')===key).length
  );
  ch2.update('none');
}
function protoBadge(p){
  const m={
    'vless-ws':['VLESS · WS','pc-ws'],
    'vless-xhttp-packet-up':['VLESS · XHTTP · packet-up','pc-xhttp'],
    'vless-xhttp-stream-up':['VLESS · XHTTP · stream-up','pc-xhttp'],
    'vmess-ws':['VMess · WS','pc-ws'],
    'vmess-xhttp-packet-up':['VMess · XHTTP · packet-up','pc-xhttp'],
    'vmess-xhttp-stream-up':['VMess · XHTTP · stream-up','pc-xhttp'],
    'trojan-ws':['Trojan · WS','pc-trojan'],
    'trojan-xhttp-packet-up':['Trojan · XHTTP · packet-up','pc-xhttp'],
    'trojan-xhttp-stream-up':['Trojan · XHTTP · stream-up','pc-xhttp'],
    'shadowsocks-ws':['Shadowsocks · WS','pc-ws']
  };
  const aliases={vless:'vless-ws',vmess:'vmess-ws',trojan:'trojan-ws',shadowsocks:'shadowsocks-ws'};
  const v=m[p]||m[aliases[p]]||[String(p||'Unknown protocol'),'pc-ws'];
  return `<span class="proto-chip ${v[1]}">${v[0]}</span>`;
}
async function checkAuth(){try{const r=await fetch('/api/me');const d=await r.json();if(!d.authenticated)location.href='/login';}catch(e){location.href='/login'}}
async function logout(){try{await fetch('/api/logout',{method:'POST'})}catch(e){}location.href='/login'}
document.getElementById('logout-btn').addEventListener('click',logout);
async function authF(url,opts={}){
  const r=await fetch(url,opts);
  if(r.status===401){location.href='/login';throw new Error('unauthorized')}
  return r;
}
function setQuota(val,unit,el){
  document.getElementById('nl-val').value = val===0?'':val;
  document.getElementById('nl-unit').value = unit;
  document.querySelectorAll('#quota-chips .chip').forEach(c=>c.classList.remove('active'));
  el.classList.add('active');
}
function setExpiry(days,el){
  document.getElementById('nl-exp').value = days===0?'':days;
  document.querySelectorAll('#exp-chips .chip').forEach(c=>c.classList.remove('active'));
  el.classList.add('active');
}
function setIpLimit(n,el){
  document.getElementById('nl-iplimit').value = n;
  document.querySelectorAll('#iplimit-chips .chip').forEach(c=>c.classList.remove('active'));
  el.classList.add('active');
}
function setSpeedLimit(n,el){
  document.getElementById('nl-speed').value = n;
  document.getElementById('nl-speed-unit').value = 'MBIT';
  document.querySelectorAll('#speed-chips .chip').forEach(c=>c.classList.remove('active'));
  el.classList.add('active');
}
const sb=document.getElementById('sb'),overlay=document.getElementById('overlay');
function openSb(){sb.classList.add('open');overlay.classList.add('show')}
function closeSb(){sb.classList.remove('open');overlay.classList.remove('show')}
document.getElementById('open-sb').addEventListener('click',openSb);
document.getElementById('close-sb').addEventListener('click',closeSb);
overlay.addEventListener('click',closeSb);
/* Old page ids still work (e.g. navTo('errors')) and open the right tab of the merged page. */
const OMID_PG_ALIAS={subscriptions:['users'],traffic:['overview','traffic'],errors:['logs','errors'],security:['settings','account'],testws:['settings','diagnostics']};
const OMID_PG_TABGROUP={overview:'ov',logs:'lg',settings:'st'};
function pgTab(group,key){
  document.querySelectorAll('.tabbar[data-tabgroup="'+group+'"] .tab-btn').forEach(b=>b.classList.toggle('on',b.dataset.tab===key));
  document.querySelectorAll('.tabpane[data-tabgroup="'+group+'"]').forEach(p=>p.classList.toggle('on',p.dataset.tab===key));
  try{
    if(group==='ov'&&key==='traffic')requestAnimationFrame(()=>{try{if(ch3)ch3.resize()}catch(e){}});
    if(group==='ov'&&key==='main')fetchSys();
    if(group==='lg'&&key==='errors')loadErrs();
    if(group==='lg'&&key==='activity')loadActivity();
    if(group==='st'&&key==='appearance')syncFx();
  }catch(e){}
}
function navTo(name,tab){
  if(OMID_PG_ALIAS[name]){const al=OMID_PG_ALIAS[name];name=al[0];tab=tab||al[1];}
  document.querySelectorAll('.nav-it').forEach(n=>n.classList.toggle('on',n.dataset.pg===name));
  document.querySelectorAll('.pg').forEach(p=>p.classList.toggle('on',p.id==='pg-'+name));
  const loaders={
    overview:fetchSys,
    inbounds:loadInbounds,
    users:loadLinks,
    connections:loadConns,
    logs:()=>{loadActivity();loadErrs();},
    settings:loadAccount,
    telegram:tgLoad
  };
  if(loaders[name])loaders[name]();
  if(tab&&OMID_PG_TABGROUP[name])pgTab(OMID_PG_TABGROUP[name],tab);
  closeSb();window.scrollTo({top:0,behavior:'smooth'});
}
/* ── Server resources (dashboard card) ── */
function fmtBytes(n){
  if(n==null||isNaN(n))return '—';
  const u=['B','KB','MB','GB','TB'];let i=0;
  while(n>=1024&&i<u.length-1){n/=1024;i++}
  return n.toFixed(i?1:0)+' '+u[i];
}
function setSysTile(id,pct,sub){
  const v=document.getElementById('sys-'+id),b=document.getElementById('sys-'+id+'-bar'),t=document.getElementById('sys-'+id+'-sub');
  if(v)v.textContent=(pct==null)?'—':Math.round(pct)+'%';
  if(b)b.style.width=(pct==null?0:Math.max(0,Math.min(100,pct)))+'%';
  if(t)t.textContent=sub||'—';
}
async function fetchSys(){
  if(!document.getElementById('sys-card'))return;
  try{
    const r=await authF('/api/system');if(!r||!r.ok)return;
    const d=await r.json();
    const load=(d.load&&d.load.length)?' · load '+d.load.join(' / '):'';
    setSysTile('cpu',d.cpu_percent,(d.cores?d.cores+' cores':'')+load);
    setSysTile('ram',d.mem_percent,d.mem_total?fmtBytes(d.mem_used)+' / '+fmtBytes(d.mem_total):'');
    setSysTile('disk',d.disk_percent,d.disk_total?fmtBytes(d.disk_used)+' / '+fmtBytes(d.disk_total):'');
    const rx=document.getElementById('sys-rx'),tx=document.getElementById('sys-tx'),ns=document.getElementById('sys-net-sub'),mt=document.getElementById('sys-meta');
    if(rx)rx.textContent=d.net_rx_bps==null?'—':fmtBytes(d.net_rx_bps)+'/s';
    if(tx)tx.textContent=d.net_tx_bps==null?'—':fmtBytes(d.net_tx_bps)+'/s';
    if(ns)ns.textContent=d.net_rx_total==null?'—':'Total ↓ '+fmtBytes(d.net_rx_total)+' · ↑ '+fmtBytes(d.net_tx_total);
    if(mt)mt.textContent=(d.platform||'').indexOf('linux')===0?'Linux':(d.platform||'—');
  }catch(e){}
}
/* ── Visual effects switch (Settings > Appearance) ── */
function syncFx(){
  const card=document.getElementById('fx-card');
  if(card&&!window.omidSetFx){card.style.display='none';return;}
  const cur=document.documentElement.getAttribute('data-fx')||'full';
  document.querySelectorAll('#fx-seg button').forEach(b=>b.classList.toggle('on',b.dataset.fx===cur));
}
function setFx(m){if(window.omidSetFx){window.omidSetFx(m);syncFx();toast('Effects: '+m.charAt(0).toUpperCase()+m.slice(1),'ok');}}
document.querySelectorAll('.nav-it').forEach(el=>el.addEventListener('click',()=>navTo(el.dataset.pg)));
function openModal(id){document.getElementById(id).classList.add('open')}
function closeModal(id){document.getElementById(id).classList.remove('open')}
let prevTraf=0,ch1,ch2,ch3;
async function fetchStats(){
  try{
    const r=await authF('/stats'),d=await r.json();
    document.getElementById('m-conns').textContent=d.active_connections;
    document.getElementById('m-traffic').innerHTML=d.total_traffic_mb.toFixed(1)+'<span class="m-unit">MB</span>';
    document.getElementById('m-alinks').textContent=d.active_links??'—';
    document.getElementById('m-lsub').textContent='of '+d.links_count+' configurations';
    document.getElementById('errs-badge').textContent=(d.unique_errors!==undefined?d.unique_errors:d.total_errors);
    document.getElementById('uptime-inline').textContent=d.uptime;
    document.getElementById('uptime-badge').textContent='OMIDIRAN · '+d.uptime;
    document.getElementById('last-upd').textContent='Last update: '+new Date().toLocaleTimeString('en-US');
    document.getElementById('conns-live').innerHTML='<span class="dot dg pulse"></span> '+d.active_connections+' Connect';
    document.getElementById('t-traffic').innerHTML=d.total_traffic_mb.toFixed(1)+'<span class="m-unit">MB</span>';
    const delta=d.total_traffic_mb-prevTraf,pct=Math.min(100,Math.round((delta/50)*100));
    document.getElementById('bw-pct').textContent=pct+'%';
    document.getElementById('bw-bar').style.width=pct+'%';
    prevTraf=d.total_traffic_mb;
    if(d.hourly){
      const labels=Object.keys(d.hourly).sort(),vals=labels.map(k=>+(d.hourly[k]/1024**2).toFixed(2));
      [ch1,ch3].forEach(c=>{if(!c)return;c.data.labels=labels;c.data.datasets[0].data=vals;c.update()});
      if(vals.length){const avg=vals.reduce((a,b)=>a+b,0)/vals.length,peak=Math.max(...vals);document.getElementById('t-avg').innerHTML=avg.toFixed(2)+'<span class="m-unit">MB</span>';document.getElementById('t-peak').innerHTML=peak.toFixed(2)+'<span class="m-unit">MB</span>';}
    }
  }catch(e){console.error(e)}
}
/* ═════════ LOGS PAGE (grouped / filterable) ═════════ */
const LG_T={
  en:{search:'Search logs…',all:'All',connection:'Connections',link:'Configs',sub:'Subscriptions',auth:'Sign in',system:'System',
      events:'Events',connections:'Connections',warnings:'Warnings',errors:'Errors',uniq:'Unique errors',occ:'Total occurrences',
      today:'Today',yesterday:'Yesterday',first:'first',last:'last',times:'times',none:'No activity logs yet',noMatch:'Nothing matches your filter',
      noErr:'No errors',clear:'Clear',cActs:'Clear all activity logs?',cErrs:'Clear all error logs?',more:'older entries hidden — use search to narrow down',
      eAll:'All',eErr:'Errors',eWarn:'Warnings',repeated:'Repeated'},
  fa:{search:'جستجو در لاگ‌ها…',all:'همه',connection:'اتصال‌ها',link:'کانفیگ‌ها',sub:'اشتراک‌ها',auth:'ورود',system:'سیستم',
      events:'رویدادها',connections:'اتصال‌ها',warnings:'هشدارها',errors:'خطاها',uniq:'خطاهای یکتا',occ:'کل دفعات رخداد',
      today:'امروز',yesterday:'دیروز',first:'اولین',last:'آخرین',times:'بار',none:'هنوز لاگی ثبت نشده',noMatch:'موردی با این فیلتر پیدا نشد',
      noErr:'خطایی وجود ندارد',clear:'پاک‌سازی',cActs:'همه‌ی لاگ‌های فعالیت پاک شوند؟',cErrs:'همه‌ی لاگ‌های خطا پاک شوند؟',more:'ورودی‌های قدیمی‌تر پنهان شدند — از جستجو استفاده کنید',
      eAll:'همه',eErr:'خطاها',eWarn:'هشدارها',repeated:'تکراری'}
};
function lgt(k){const d=LG_T[uiLang]||LG_T.en;return d[k]!==undefined?d[k]:(LG_T.en[k]||k)}
let lgData=[],lgKind='all',lgQ='',lgErrs=[],lgELevel='all';
const LG_FA=[
  [/^Server started$/,'سرور راه‌اندازی شد'],
  [/^Failed login attempt from (.+)$/,'تلاش ورود ناموفق از $1'],
  [/^Successful panel login from (.+)$/,'ورود موفق به پنل از $1'],
  [/^Panel credentials changed: (.+)$/,'اطلاعات ورود پنل تغییر کرد: $1'],
  [/^Panel password changed$/,'رمز عبور پنل تغییر کرد'],
  [/^Config "(.+?)" created$/,'کانفیگ «$1» ساخته شد'],
  [/^Config "(.+?)" deleted$/,'کانفیگ «$1» حذف شد'],
  [/^Config "(.+?)" enabled$/,'کانفیگ «$1» فعال شد'],
  [/^Config "(.+?)" disabled$/,'کانفیگ «$1» غیرفعال شد'],
  [/^Config "(.+?)" updated: (.+)$/,'کانفیگ «$1» ویرایش شد: $2'],
  [/^Config "(.+?)" updated$/,'کانفیگ «$1» ویرایش شد'],
  [/^Config "(.+?)" usage reset$/,'مصرف کانفیگ «$1» ریست شد'],
  [/^Config "(.+?)" added to group$/,'کانفیگ «$1» به گروه اضافه شد'],
  [/^Config "(.+?)" removed from group$/,'کانفیگ «$1» از گروه خارج شد'],
  [/^Sub Token for config "(.+?)" set: (.+)$/,'Sub Token کانفیگ «$1» تنظیم شد: $2'],
  [/^Group "(.+?)" created$/,'گروه «$1» ساخته شد'],
  [/^Group "(.+?)" deleted$/,'گروه «$1» حذف شد'],
  [/^Telegram bot enabled(?: \(@(.+)\))?$/,function(m,u){return 'ربات تلگرام فعال شد'+(u?' (@'+u+')':'')}],
  [/^Telegram bot disabled(?: \(@(.+)\))?$/,function(m,u){return 'ربات تلگرام غیرفعال شد'+(u?' (@'+u+')':'')}],
  [/^Telegram bot stopped$/,'ربات تلگرام متوقف شد']
];
function lgMsg(raw){
  const m=cleanLogText(raw);
  if(uiLang==='en')return translateLogMessage(raw,'en');
  for(let i=0;i<LG_FA.length;i++){if(LG_FA[i][0].test(m))return m.replace(LG_FA[i][0],LG_FA[i][1])}
  return String(raw||'');  /* keep ZWNJ of untouched Persian text */
}
const LG_ICON={ok:'ti-circle-check',err:'ti-circle-x',warn:'ti-alert-triangle',info:'ti-info-circle'};
const LG_MAX_ROWS=300;
function lgLoc(){return uiLang==='en'?'en-US':'fa-IR'}
function lgAgo(iso){
  const s=Math.max(0,(Date.now()-new Date(iso).getTime())/1000);
  let rtf;try{rtf=new Intl.RelativeTimeFormat(uiLang==='en'?'en':'fa',{numeric:'auto'})}catch(e){return ''}
  if(s<60)return rtf.format(0,'second');
  if(s<3600)return rtf.format(-Math.floor(s/60),'minute');
  if(s<86400)return rtf.format(-Math.floor(s/3600),'hour');
  return rtf.format(-Math.floor(s/86400),'day');
}
function lgDay(iso){
  const d=new Date(iso),n=new Date();
  const k=x=>x.getFullYear()*10000+x.getMonth()*100+x.getDate();
  const y=new Date(n);y.setDate(n.getDate()-1);
  if(k(d)===k(n))return lgt('today');
  if(k(d)===k(y))return lgt('yesterday');
  return d.toLocaleDateString(lgLoc(),{year:'numeric',month:'long',day:'numeric'});
}
function lgApplyLang(){
  const q=document.getElementById('lg2-q');if(q)q.placeholder=lgt('search');
  const c=document.getElementById('lg2-clear-label');if(c)c.textContent=lgt('clear');
}
function lgChip(label,count,on,fn){
  return `<button class="lg2-chip${on?' on':''}" onclick="${fn}">${esc(label)}${count!==null?` <i>${count}</i>`:''}</button>`;
}
function lgStat(val,label,cls){return `<div class="lg2-stat ${cls||''}"><b>${val}</b><span>${esc(label)}</span></div>`}
function lgSetQ(v){lgQ=(v||'').trim().toLowerCase();renderActivity()}
function lgSetKind(k){lgKind=k;renderActivity()}
function lgSetELevel(l){lgELevel=l;renderErrs()}

async function loadActivity(){
  try{
    const r=await authF('/api/activity'),d=await r.json();
    lgData=(d.logs||[]).slice().reverse();
    renderActivity();
  }catch(e){console.error(e)}
}
function renderActivity(){
  lgApplyLang();
  const el=document.getElementById('logs-list');if(!el)return;
  const kindFa={link:lgt('link'),sub:lgt('sub'),auth:lgt('auth'),connection:lgt('connection'),system:lgt('system')};
  const msgOf=l=>lgMsg(l.message);

  /* stats + chips are computed on the whole data set, not the filtered one */
  const kc={};let conn=0,warn=0,err=0;
  lgData.forEach(l=>{kc[l.kind]=(kc[l.kind]||0)+1;if(l.kind==='connection')conn+=(l.count||1);if(l.level==='warn')warn++;if(l.level==='err')err++;});
  document.getElementById('lg2-stats').innerHTML=
    lgStat(lgData.length,lgt('events'))+lgStat(conn,lgt('connections'))+lgStat(warn,lgt('warnings'),warn?'warn':'')+lgStat(err,lgt('errors'),err?'err':'');
  const kinds=['connection','link','sub','auth','system'].filter(k=>kc[k]);
  document.getElementById('lg2-chips').innerHTML=
    lgChip(lgt('all'),lgData.length,lgKind==='all',"lgSetKind('all')")+
    kinds.map(k=>lgChip(kindFa[k]||k,kc[k],lgKind===k,`lgSetKind('${k}')`)).join('');

  let rows=lgData.filter(l=>lgKind==='all'||l.kind===lgKind);
  if(lgQ)rows=rows.filter(l=>(msgOf(l)+' '+((l.meta&&l.meta.ip)||'')+' '+((l.meta&&l.meta.label)||'')).toLowerCase().includes(lgQ));
  if(!rows.length){
    el.innerHTML=`<div class="lg2-empty"><i class="ti ti-history-toggle"></i> ${esc(lgData.length?lgt('noMatch'):lgt('none'))}</div>`;return;
  }
  const hidden=Math.max(0,rows.length-LG_MAX_ROWS);rows=rows.slice(0,LG_MAX_ROWS);
  let out='',day='';
  rows.forEach(l=>{
    const dl=lgDay(l.time);
    if(dl!==day){day=dl;out+=`<div class="lg2-day">${esc(dl)}</div>`}
    const cnt=l.count||1;
    const t=new Date(l.time).toLocaleTimeString(lgLoc(),{hour:'2-digit',minute:'2-digit'});
    const full=new Date(l.time).toLocaleString(lgLoc());
    const firstTxt=cnt>1&&l.first_time?` · ${esc(lgt('first'))}: ${esc(new Date(l.first_time).toLocaleString(lgLoc()))}`:'';
    out+=`<div class="lg2-row">
      <div class="lg2-ic ${esc(l.level)}"><i class="ti ${LG_ICON[l.level]||LG_ICON.info}"></i></div>
      <div class="lg2-body">
        <div class="lg2-msg">${esc(msgOf(l))}${cnt>1?`<span class="lg2-cnt${cnt>=20?' hot':''}" title="${esc(lgt('repeated'))}">×${cnt}</span>`:''}</div>
        <div class="lg2-meta"><span class="lg2-tag">${esc(kindFa[l.kind]||l.kind)}</span><span title="${esc(full)}">${esc(t)} · ${esc(lgAgo(l.time))}</span>${firstTxt?`<span>${firstTxt.slice(3)}</span>`:''}</div>
      </div></div>`;
  });
  if(hidden)out+=`<div class="lg2-more">+${hidden} ${esc(lgt('more'))}</div>`;
  el.innerHTML=out;
}

async function loadErrs(){
  try{
    const r=await authF('/api/errors'),d=await r.json();
    lgErrs=(d.errors||[]).slice().reverse();
    const b=document.getElementById('errs-badge');if(b)b.textContent=lgErrs.length;
    renderErrs();
  }catch(e){console.error(e)}
}
function lgSrc(t){
  t=String(t||'app').toLowerCase();
  if(t.indexOf('shadowsocks')>=0||t==='ss')return 'Shadowsocks';
  for(const k of ['vless','vmess','trojan','xhttp'])if(t.indexOf(k)>=0)return k.toUpperCase();
  return t==='app'?'APP':t.toUpperCase();
}
function renderErrs(){
  lgApplyLang();
  const el=document.getElementById('errs-full');if(!el)return;
  const nErr=lgErrs.filter(e=>e.level==='error').length,nWarn=lgErrs.length-nErr;
  const occ=lgErrs.reduce((a,e)=>a+(e.count||1),0);
  const st=document.getElementById('lg2-estats');
  if(st)st.innerHTML=lgStat(lgErrs.length,lgt('uniq'),lgErrs.length?'err':'ok')+lgStat(occ,lgt('occ'))+lgStat(nErr,lgt('errors'),nErr?'err':'')+lgStat(nWarn,lgt('warnings'),nWarn?'warn':'');
  const ch=document.getElementById('lg2-echips');
  if(ch)ch.innerHTML=lgChip(lgt('eAll'),lgErrs.length,lgELevel==='all',"lgSetELevel('all')")+lgChip(lgt('eErr'),nErr,lgELevel==='error',"lgSetELevel('error')")+lgChip(lgt('eWarn'),nWarn,lgELevel==='warn',"lgSetELevel('warn')");
  const rows=lgErrs.filter(e=>lgELevel==='all'||e.level===lgELevel);
  if(!rows.length){
    el.innerHTML=lgErrs.length?`<div class="lg2-empty"><i class="ti ti-filter-off"></i> ${esc(lgt('noMatch'))}</div>`
      :`<div class="lg2-empty ok"><i class="ti ti-circle-check"></i> ${esc(lgt('noErr'))}</div>`;
    return;
  }
  el.innerHTML=rows.map(e=>{
    const cnt=e.count||1,lvl=e.level==='error'?'err':'warn';
    const full=new Date(e.time).toLocaleString(lgLoc());
    return `<div class="lg2-row">
      <div class="lg2-ic ${lvl}"><i class="ti ${LG_ICON[lvl]}"></i></div>
      <div class="lg2-body">
        <div class="lg2-msg mono">${esc(e.error)}${e.url?' — '+esc(e.url):''}${cnt>1?`<span class="lg2-cnt${cnt>=20?' hot':''}" title="${esc(lgt('repeated'))}">×${cnt}</span>`:''}</div>
        <div class="lg2-meta"><span class="lg2-tag">${esc(lgSrc(e.type))}</span><span title="${esc(full)}">${esc(lgt('last'))}: ${esc(lgAgo(e.time))}</span>${cnt>1&&e.first_time?`<span>${esc(lgt('first'))}: ${esc(new Date(e.first_time).toLocaleString(lgLoc()))}</span>`:''}</div>
      </div></div>`;
  }).join('');
}
async function lgClear(){
  const b=document.querySelector('.tabbar[data-tabgroup="lg"] .tab-btn.on');
  const errs=b&&b.dataset.tab==='errors';
  if(!confirm(errs?lgt('cErrs'):lgt('cActs')))return;
  try{await authF(errs?'/api/errors/clear':'/api/activity/clear',{method:'POST'});}catch(e){console.error(e)}
  if(errs){await loadErrs();try{fetchStats()}catch(e){}}else await loadActivity();
}
let allSubsList=[],allLinksList=[],allInboundsList=[];
function renderInboundChoices(inbounds){
  const box=document.getElementById('nl-inbounds-list');
  if(!box)return;
  const previous=new Set(Array.from(box.querySelectorAll('input[name="nl-inbounds"]:checked')).map(el=>el.value));
  if(!previous.size && !box.dataset.initialized) inbounds.forEach(x=>previous.add(x.id));
  box.dataset.initialized='1';
  if(!inbounds.length){
    box.innerHTML='<div class="user-inbound-loading">No built-in Inbounds are available yet.</div>';
    return;
  }
  box.innerHTML=inbounds.map(inb=>`
    <label class="user-inbound-choice">
      <input type="checkbox" name="nl-inbounds" value="${esc(inb.id)}" ${previous.has(inb.id)?'checked':''}>
      <span>${esc(inb.remark||inb.protocol)}</span>
    </label>`
  ).join('');
}
async function loadInbounds(){
  try{
    const r=await authF('/api/inbounds');
    if(!r.ok)throw new Error('inbound list failed');
    const d=await r.json();
    allInboundsList=d.inbounds||[];
    const cnt=document.getElementById('inbounds-pg-cnt');
    if(cnt)cnt.textContent=allInboundsList.length+' Inbounds';
    const grid=document.getElementById('inbounds-grid');
    const empty=document.getElementById('inbounds-empty');
    renderInboundChoices(allInboundsList);
    if(!grid||!empty)return;
    if(!allInboundsList.length){grid.innerHTML='';empty.style.display='block';return;}
    empty.style.display='none';
    const iconFor={vless:'ti-link',vmess:'ti-shield-lock',trojan:'ti-shield-check',shadowsocks:'ti-key'};
    const details=(key,value,full=false,code=false)=>`
      <div class="inbound-info-detail ${full?'full':''}">
        <div class="inbound-info-key">${key}</div>
        <div class="inbound-info-value ${code?'code':''}">${value}</div>
      </div>`;
    grid.innerHTML=allInboundsList.map(inb=>{
      const protocol=String(inb.protocol||'').split('-')[0];
      const icon=iconFor[protocol]||'ti-network';
      const path=String(inb.path_template||'—');
      const host=String(inb.public_host||'');
      const port=Number(inb.public_port||inb.port)||443;
      const isSS=protocol==='shadowsocks';
      const identity={
        vless:'Per-user UUID',
        vmess:'Per-user UUID · AEAD auto',
        trojan:'Per-user password',
        shadowsocks:'Per-user AEAD password'
      }[protocol]||'Per-user credential';
      const encryption={
        vless:'none',
        vmess:'auto',
        trojan:'Password authentication over TLS',
        shadowsocks:String(inb.ss_method||'aes-256-gcm')
      }[protocol]||'TLS';
      return `
      <article class="inbound-info-card">
        <div class="inbound-info-head">
          <div class="inbound-info-identity">
            <div class="inbound-info-icon"><i class="ti ${icon}"></i></div>
            <div style="min-width:0">
              <div class="inbound-info-title">${esc(inb.remark||'Inbound')}</div>
              <div class="inbound-info-subtitle">${protoBadge(inb.protocol)} · Xray Core</div>
            </div>
          </div>
          <span class="inbound-readonly-chip"><i class="ti ti-lock"></i> READ ONLY</span>
        </div>
        <div class="inbound-info-details">
          ${details('<i class="ti ti-server"></i> Public host',esc(host),true,true)}
          ${details('<i class="ti ti-route"></i> Public port',String(port))}
          ${details('<i class="ti ti-transfer"></i> Transport','WebSocket')}
          ${details('<i class="ti ti-lock"></i> Security','TLS')}
          ${details('<i class="ti ti-fingerprint"></i> Fingerprint',esc(inb.fingerprint||'chrome'))}
          ${details('<i class="ti ti-radio-tower"></i> ALPN',esc(inb.alpn||'http/1.1'))}
          ${details('<i class="ti ti-id"></i> Authentication',esc(identity))}
          ${details('<i class="ti ti-shield-lock"></i> Encryption / credential mode',esc(encryption),true,true)}
          ${details('<i class="ti ti-globe"></i> TLS SNI',esc(host),true,true)}
          ${details('<i class="ti ti-link"></i> Public WS path',esc(path),true,true)}
          ${isSS?details('<i class="ti ti-plug-connected"></i> Client plugin','v2ray-plugin · WebSocket · TLS · mux=0',true,true):''}
        </div>
        <div class="inbound-info-footer">
          <span><i class="ti ti-users"></i> Assigned users</span>
          <strong>${Number(inb.users_count)||0} <small>· ${Number(inb.active_users)||0} active</small></strong>
        </div>
      </article>`;
    }).join('');
    applyUiLang();
  }catch(e){console.error(e)}
}
async function loadLinks(){
  try{
    const [lr,ir]=await Promise.all([authF('/api/users'),authF('/api/inbounds')]);
    if(!lr.ok||!ir.ok)throw new Error('Could not load Users or Inbounds');
    const {users:profiles=[]}=await lr.json();
    const {inbounds=[]}=await ir.json();
    allLinksList=profiles;allInboundsList=inbounds;
    renderInboundChoices(inbounds);
    updateProtocolDistribution(profiles);
    const groups=new Map();
    profiles.forEach(profile=>{
      const userId=profile.user_id||profile.user_group_id||profile.uuid;
      if(!groups.has(userId))groups.set(userId,[]);
      groups.get(userId).push(profile);
    });
    const grouped=Array.from(groups.entries());
    const userCount=grouped.length;
    const userMetric=document.getElementById('m-subs');
    if(userMetric)userMetric.textContent=userCount;
    const count=document.getElementById('links-pg-cnt');
    if(count)count.textContent=userCount+' Users';
    const badge=document.getElementById('lsummary-badge');
    if(badge)badge.textContent=userCount;
    const grid=document.getElementById('links-grid');
    const empty=document.getElementById('links-empty');
    if(!grid||!empty)return;
    if(!grouped.length){
      grid.innerHTML='';
      empty.style.display='block';
      document.getElementById('lsummary').innerHTML='<div class="empty"><i class="ti ti-user-off"></i><p>No users yet</p></div>';
      return;
    }
    empty.style.display='none';
    grid.innerHTML=grouped.map(([userId,userProfiles])=>{
      const first=userProfiles[0];
      const label=first.label||first.email||'User';
      const clientUuid=first.client_uuid||first.uuid||'—';
      const shortClientUuid=clientUuid==='—'?'—':clientUuid.slice(0,8)+'…';
      const subToken=first.user_sub_token||first.sub_token||'—';
      const used=Math.max(0,Number(first.user_used_bytes??userProfiles.reduce((sum,p)=>sum+(Number(p.used_bytes)||0),0))||0);
      const limit=Math.max(0,Number(first.user_limit_bytes??first.limit_bytes)||0);
      const usedLabel=fmtB(used);
      const limitLabel=limit>0?fmtB(limit):'Unlimited';
      const usagePercent=limit>0?Math.min(100,Math.max(0,(used/limit)*100)):0;
      const usagePercentLabel=Math.round(usagePercent);
      const usageTone=usagePercent>=90?'critical':'';
      const expiry=first.expires_at||null;
      const expired=!!first.expired;
      const expiryTimestamp=expiry?Date.parse(expiry):NaN;
      const remainingDays=Number.isFinite(expiryTimestamp)?Math.ceil((expiryTimestamp-Date.now())/86400000):null;
      const expiryTone=!expiry?'unlimited':(!Number.isFinite(remainingDays)||expired||remainingDays<=0)?'expired':remainingDays<=3?'warning':'normal';
      const expiryDisplay=!expiry?'Unlimited':expiryTone==='expired'?'Expired':String(remainingDays)+(remainingDays===1?' day remaining':' days remaining');
      const usageAria=limit>0?usedLabel+' of '+limitLabel+' ('+usagePercentLabel+'% used)':usedLabel+' used, unlimited quota';
      const ipLimit=Number(first.ip_limit)||0;
      const activeIps=Number(first.user_connected_ips)||0;
      const activeProfiles=userProfiles.filter(p=>p.allowed!==undefined?!!p.allowed:(p.active&&!p.expired)).length;
      const subUrl=first.sub_url||location.protocol+'//'+location.host+'/sub/'+encodeURIComponent(first.sub_token||userId);
      const inboundBadges=userProfiles.map(profile=>{
        const inboundName=profile.inbound?.remark||inbounds.find(item=>item.id===profile.inbound_id)?.remark||profile.protocol||'Inbound';
        return '<span class="user-inbound-chip">'+esc(inboundName)+'</span>';
      }).join('');
      const safeSubUrlJs=JSON.stringify(subUrl).replace(/"/g,'&quot;').replace(/</g,'&lt;');
      const safeLabelJs=JSON.stringify(label).replace(/"/g,'&quot;').replace(/</g,'&lt;');
      const safeUserId=esc(userId);
      const userEnabled=first.active!==false;
      const activeLabel=userEnabled?'Disable User':'Enable User';
      return '<article class="cfg-card user-group-card">' +
        '<header class="user-group-head"><div style="min-width:0;flex:1">' +
          '<div class="user-group-title">'+esc(label)+'</div>' +
          '<div class="user-group-meta"><span class="cfg-sub-tag"><i class="ti ti-network"></i> '+userProfiles.length+' Inbound(s)</span>' +
          '<span class="cfg-sub-tag"><i class="ti ti-circle-check"></i> '+activeProfiles+' active</span>' +
          '<span class="cfg-sub-tag" title="'+esc(clientUuid)+'"><i class="ti ti-fingerprint"></i> UUID: '+esc(shortClientUuid)+'</span></div></div>' +
          '<div class="user-group-status '+(userEnabled?'enabled':'disabled')+'">'+(userEnabled?'ENABLED':'DISABLED')+'</div>' +
        '</header>' +
        '<div class="user-account-summary">' +
          '<span><i class="ti ti-world"></i> '+activeIps+' / '+(ipLimit>0?ipLimit:'∞')+' IPs</span>' +
          '<span><i class="ti ti-key"></i> '+esc(subToken)+'</span>' +
        '</div>' +
        '<div class="user-usage-expiry">' +
          '<section class="user-usage-card user-usage-traffic">' +
            '<div class="user-usage-head">' +
              '<span class="user-usage-label"><i class="ti ti-database"></i> Traffic used</span>' +
              '<strong class="user-usage-value">'+usedLabel+' <small>/ '+limitLabel+'</small></strong>' +
            '</div>' +
            '<div class="user-usage-track '+(limit>0?'':'is-unlimited')+'" role="progressbar" aria-label="Traffic used" aria-valuemin="0" aria-valuemax="100" aria-valuenow="'+usagePercentLabel+'" aria-valuetext="'+esc(usageAria)+'">' +
              '<span class="user-usage-fill '+usageTone+'" style="width:'+usagePercent+'%"></span>' +
            '</div>' +
            '<div class="user-usage-foot"><span>'+(limit>0?'Quota usage':'Unlimited quota')+'</span><strong>'+(limit>0?usagePercentLabel+'%':'∞')+'</strong></div>' +
          '</section>' +
          '<section class="user-usage-card user-expiry-card '+expiryTone+'">' +
            '<span class="user-usage-label"><i class="ti ti-calendar-time"></i> Days remaining</span>' +
            '<strong class="user-expiry-value">'+esc(expiryDisplay)+'</strong>' +
          '</section>' +
        '</div>' +
        '<div class="user-card-inbounds">'+inboundBadges+'</div>' +
        '<div class="user-card-actions">' +
          '<div class="user-action-group" aria-label="Subscription actions">' +
            '<button class="btn btn-sm btn-g btn-icon" onclick="openUserSubscription('+safeSubUrlJs+')" title="Open subscription page" aria-label="Open subscription page"><i class="ti ti-external-link"></i></button>' +
            '<button class="btn btn-sm btn-g btn-icon" onclick="copyUserSubscription('+safeSubUrlJs+')" title="Copy subscription URL" aria-label="Copy subscription URL"><i class="ti ti-copy"></i></button>' +
            '<button class="btn btn-sm btn-g btn-icon" onclick="showUserSubscriptionQR('+safeSubUrlJs+','+safeLabelJs+')" title="Subscription QR" aria-label="Subscription QR"><i class="ti ti-qrcode"></i></button>' +
          '</div>' +
          '<span class="user-actions-separator" aria-hidden="true"></span>' +
          '<div class="user-action-group" aria-label="User management actions">' +
            '<button class="btn btn-sm btn-amber btn-icon" onclick="openEditUser(\''+safeUserId+'\')" title="Edit User" aria-label="Edit User"><i class="ti ti-edit"></i></button>' +
            '<button class="btn btn-sm btn-amber btn-icon" onclick="resetUserUsage(\''+safeUserId+'\')" title="Reset traffic" aria-label="Reset traffic"><i class="ti ti-refresh"></i></button>' +
          '</div>' +
          '<span class="user-actions-separator" aria-hidden="true"></span>' +
          '<label class="user-status-switch" title="'+activeLabel+'">' +
            '<input type="checkbox" role="switch" '+(userEnabled?'checked':'')+' aria-checked="'+(userEnabled?'true':'false')+'" aria-label="'+activeLabel+'" onchange="toggleUserActive(\''+safeUserId+'\',this.checked,this)">' +
            '<span class="user-switch-track"><span class="user-switch-thumb"></span></span>' +
            '<span class="user-switch-label">'+(userEnabled?'Enabled':'Disabled')+'</span>' +
          '</label>' +
          '<button class="btn btn-sm btn-d btn-icon" onclick="deleteUserGroup(\''+safeUserId+'\')" title="Delete User" aria-label="Delete User"><i class="ti ti-trash"></i></button>' +
        '</div></article>';
    }).join('');
    document.getElementById('lsummary').innerHTML=grouped.slice(0,6).map(([userId,userProfiles])=>{
      const label=userProfiles[0].label||'User';
      const used=Number(userProfiles[0].user_used_bytes??userProfiles.reduce((sum,p)=>sum+(Number(p.used_bytes)||0),0));
      return '<div class="sr"><span class="sr-k" style="gap:5px"><i class="ti ti-user" style="color:var(--green)"></i>'+esc(label)+' <small>· '+userProfiles.length+' profile(s)</small></span><span class="sr-v" style="font-size:10px">'+fmtB(used)+' used</span></div>';
    }).join('');
    applyUiLang();
  }catch(e){console.error(e)}
}
async function createLink(){
  const label=document.getElementById('nl-label').value.trim();
  const client_uuid=document.getElementById('nl-client-uuid').value.trim();
  const inbound_ids=Array.from(document.querySelectorAll('input[name="nl-inbounds"]:checked')).map(input=>input.value);
  if(!inbound_ids.length){toast('Select at least one Inbound','err');return;}
  const val=document.getElementById('nl-val').value;
  const unit=document.getElementById('nl-unit').value;
  const exp=document.getElementById('nl-exp').value;
  const note=document.getElementById('nl-note').value.trim();
  const ip_limit=Number(document.getElementById('nl-iplimit').value)||0;
  const speed_limit_value=Number(document.getElementById('nl-speed').value)||0;
  const speed_limit_unit=document.getElementById('nl-speed-unit').value;
  const sub_token=document.getElementById('nl-token').value.trim();
  try{
    const r=await authF('/api/users',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({
      inbound_ids,email:label,client_uuid,limit_value:val||0,limit_unit:unit,
      expires_days:exp||0,note,ip_limit,speed_limit_value,speed_limit_unit,sub_token
    })});
    const d=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(d.detail||'User creation failed');
    ['nl-label','nl-client-uuid','nl-note','nl-token'].forEach(id=>{
      const field=document.getElementById(id);if(field)field.value='';
    });
    document.getElementById('nl-val').value='1';
    document.getElementById('nl-unit').value='GB';
    document.getElementById('nl-exp').value='30';
    document.getElementById('nl-iplimit').value='0';
    document.getElementById('nl-speed').value='0';
    document.getElementById('nl-speed-unit').value='MBIT';
    const defaultPresets=[
      ['#quota-chips','setQuota(1'],
      ['#exp-chips','setExpiry(30'],
      ['#iplimit-chips','setIpLimit(0'],
      ['#speed-chips','setSpeedLimit(0']
    ];
    defaultPresets.forEach(([selector,handler])=>{
      document.querySelectorAll(selector+' .chip').forEach(chip=>{
        chip.classList.toggle('active',(chip.getAttribute('onclick')||'').includes(handler));
      });
    });
    toast('User created with '+(d.profile_count||inbound_ids.length)+' Inbound profile(s) ✓','ok');
    await loadLinks();await loadInbounds();
  }catch(e){toast(e.message||'Creation failed','err')}
}
function renderEditInboundChoices(inbounds, selectedIds){
  const box=document.getElementById('el-inbounds-list');
  if(!box)return;
  const selected=new Set(selectedIds||[]);
  if(!inbounds.length){
    box.innerHTML='<div class="user-inbound-loading">No built-in Inbounds are available.</div>';
    return;
  }
  box.innerHTML=inbounds.map(inb=>`
    <label class="user-inbound-choice">
      <input type="checkbox" name="el-inbounds" value="${esc(inb.id)}" ${selected.has(inb.id)?'checked':''} onchange="syncEditInboundSelectAll()">
      <span>${esc(inb.remark||inb.protocol)}</span>
    </label>`
  ).join('');
  syncEditInboundSelectAll();
}
function toggleEditInboundSelectAll(checked){
  document.querySelectorAll('#el-inbounds-list input[name="el-inbounds"]').forEach(input=>{input.checked=!!checked;});
  syncEditInboundSelectAll();
}
function syncEditInboundSelectAll(){
  const inputs=Array.from(document.querySelectorAll('#el-inbounds-list input[name="el-inbounds"]'));
  const all=document.getElementById('el-select-all');
  if(!all)return;
  const checked=inputs.filter(input=>input.checked).length;
  all.checked=inputs.length>0&&checked===inputs.length;
  all.indeterminate=checked>0&&checked<inputs.length;
}
async function toggleUserActive(userId, active, control){
  const setControlState=enabled=>{
    if(!control)return;
    control.checked=!!enabled;
    control.setAttribute('aria-checked',String(!!enabled));
    control.setAttribute('aria-label',enabled?'Disable User':'Enable User');
    const label=control.closest('.user-status-switch')?.querySelector('.user-switch-label');
    if(label)label.textContent=enabled?'Enabled':'Disabled';
  };
  if(control)control.disabled=true;
  setControlState(active);
  try{
    const r=await authF('/api/users/'+encodeURIComponent(userId),{
      method:'PATCH',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({active:!!active})
    });
    const d=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(d.detail||'Could not update User status');
    toast(active?'User enabled ✓':'User disabled ✓','ok');
    await loadLinks();await loadInbounds();
  }catch(e){
    setControlState(!active);
    toast(e.message||'Status update failed','err');
  }finally{
    if(control)control.disabled=false;
  }
}
function openUserSubscription(url){
  if(url)window.open(url,'_blank','noopener');
}
function showUserSubscriptionQR(url,label){
  showQR(url,(label||'User')+' · Subscription');
}
async function resetUserUsage(userId){
  if(!confirm('Reset traffic usage for this User across all assigned Inbounds?'))return;
  try{
    const r=await authF('/api/users/'+encodeURIComponent(userId),{
      method:'PATCH',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({reset_usage:true})
    });
    const d=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(d.detail||'Could not reset User traffic');
    toast('User traffic reset ✓','ok');
    await loadLinks();
  }catch(e){toast(e.message||'Traffic reset failed','err')}
}
async function deleteUserGroup(userId){
  if(!confirm('Delete this user and all of their Inbound profiles?'))return;
  try{
    const r=await authF('/api/users/'+encodeURIComponent(userId),{method:'DELETE'});
    const d=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(d.detail||'User deletion failed');
    toast('User and all profiles deleted ✓','ok');
    await loadLinks();await loadInbounds();
  }catch(e){toast(e.message||'User deletion failed','err')}
}
function openEditUser(userId){
  const profiles=allLinksList.filter(profile=>(profile.user_id||profile.user_group_id||profile.uuid)===userId);
  const l=profiles[0];
  if(!l)return;
  document.getElementById('el-uuid').value=userId;
  document.getElementById('el-label').value=l.label||l.email||'';
  document.getElementById('el-client-uuid').value=l.client_uuid||'';
  document.getElementById('el-note').value=l.note||'';
  document.getElementById('el-token').value=l.sub_token||'';
  if(!l.limit_bytes){document.getElementById('el-val').value='';document.getElementById('el-unit').value='GB';}
  else if(l.limit_bytes>=1024**3){document.getElementById('el-val').value=(l.limit_bytes/1024**3).toFixed(2);document.getElementById('el-unit').value='GB';}
  else{document.getElementById('el-val').value=(l.limit_bytes/1024**2).toFixed(0);document.getElementById('el-unit').value='MB';}
  const days=l.expires_at?Math.ceil((new Date(l.expires_at)-Date.now())/86400000):0;
  document.getElementById('el-exp').value=l.expires_at&&days<=0?-1:days;
  document.getElementById('el-iplimit').value=l.ip_limit||0;
  if(!l.speed_limit_bytes){document.getElementById('el-speed').value='0';document.getElementById('el-speed-unit').value='MBIT';}
  else{document.getElementById('el-speed').value=(l.speed_limit_bytes*8/1024/1024).toFixed(2);document.getElementById('el-speed-unit').value='MBIT';}
  renderEditInboundChoices(allInboundsList,profiles.map(profile=>profile.inbound_id).filter(Boolean));
  openModal('modal-edit-link');
}
async function saveEditLink(){
  const userId=document.getElementById('el-uuid').value;
  const label=document.getElementById('el-label').value.trim();
  const client_uuid=document.getElementById('el-client-uuid').value.trim();
  const note=document.getElementById('el-note').value.trim();
  const val=document.getElementById('el-val').value;
  const unit=document.getElementById('el-unit').value;
  const expInput=Number(document.getElementById('el-exp').value);
  const ip_limit=Number(document.getElementById('el-iplimit').value)||0;
  const speed_limit_value=Number(document.getElementById('el-speed').value)||0;
  const speed_limit_unit=document.getElementById('el-speed-unit').value;
  const sub_token=document.getElementById('el-token').value.trim();
  const body={label,client_uuid,note,limit_value:val||0,limit_unit:unit,ip_limit,speed_limit_value,speed_limit_unit,sub_token};
  if(Number.isFinite(expInput)&&expInput>=0)body.expires_days=expInput;
  const profiles=allLinksList.filter(profile=>(profile.user_id||profile.user_group_id||profile.uuid)===userId);
  const currentIds=new Set(profiles.map(profile=>profile.inbound_id).filter(Boolean));
  const selectedIds=Array.from(document.querySelectorAll('#el-inbounds-list input[name="el-inbounds"]:checked')).map(input=>input.value);
  if(!selectedIds.length){toast('Select at least one Inbound for this User.','err');return;}
  const selectedSet=new Set(selectedIds);
  try{
    const r=await authF('/api/users/'+encodeURIComponent(userId),{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const d=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(d.detail||'User update failed');
    const addIds=selectedIds.filter(id=>!currentIds.has(id));
    const removeIds=Array.from(currentIds).filter(id=>!selectedSet.has(id));

    if(addIds.length){
      const addResponse=await authF('/api/users/'+encodeURIComponent(userId)+'/inbounds',{
        method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({inbound_ids:addIds})
      });
      const addData=await addResponse.json().catch(()=>({}));
      if(!addResponse.ok)throw new Error(addData.detail||'Could not add selected Inbounds');
    }
    for(const inboundId of removeIds){
      const removeResponse=await authF('/api/users/'+encodeURIComponent(userId)+'/inbounds/'+encodeURIComponent(inboundId),{method:'DELETE'});
      const removeData=await removeResponse.json().catch(()=>({}));
      if(!removeResponse.ok)throw new Error(removeData.detail||'Could not remove an Inbound');
    }
    closeModal('modal-edit-link');
    toast('User and Inbounds updated ✓','ok');
    await loadLinks();await loadInbounds();
  }catch(e){toast(e.message||'Update failed','err');await loadLinks().catch(()=>{})}
}
async function copyUserSubscription(url){
  try{
    if(navigator.clipboard&&navigator.clipboard.writeText){
      await navigator.clipboard.writeText(url);
    }else{
      const field=document.createElement('textarea');
      field.value=url;field.setAttribute('readonly','');
      field.style.position='fixed';field.style.opacity='0';
      document.body.appendChild(field);field.select();
      const copied=document.execCommand('copy');field.remove();
      if(!copied)throw new Error('Clipboard unavailable');
    }
    toast('Subscription copied ✓','ok');
  }catch(e){toast('Copy failed — select the subscription URL manually','err')}
}
/* ══ OMID Styled QR Builder ══ */
function buildStyledQR(url, containerId, size){
  size = size || 280;
  const container = document.getElementById(containerId);
  if(!container) return null;
  container.innerHTML = "";
  const qr = new QRCodeStyling({
    width: size,
    height: size,
    type: "canvas",
    data: url,
    margin: 6,
    qrOptions: { errorCorrectionLevel: "M" },
    dotsOptions: {
      type: "extra-rounded",
      gradient: {
        type: "linear",
        rotation: Math.PI / 4,
        colorStops: [
          { offset: 0, color: "#4a90ff" },
          { offset: 1, color: "#b026ff" }
        ]
      }
    },
    backgroundOptions: { color: "#ffffff" },
    cornersSquareOptions: {
      type: "extra-rounded",
      gradient: {
        type: "linear",
        rotation: Math.PI / 4,
        colorStops: [
          { offset: 0, color: "#4a90ff" },
          { offset: 1, color: "#b026ff" }
        ]
      }
    },
    cornersDotOptions: {
      type: "dot",
      gradient: {
        type: "linear",
        rotation: Math.PI / 4,
        colorStops: [
          { offset: 0, color: "#4a90ff" },
          { offset: 1, color: "#b026ff" }
        ]
      }
    }
  });
  qr.append(container);
  return qr;
}

function showQR(link, title){
  // ساخت مودال QR مدرن (یک‌بار ساخته می‌شه)
  let modal = document.getElementById("qr-modal-panel");
  if(!modal){
    modal = document.createElement("div");
    modal.id = "qr-modal-panel";
    modal.style.cssText = "position:fixed;inset:0;z-index:999;background:rgba(0,0,0,.82);backdrop-filter:blur(10px);display:none;align-items:center;justify-content:center;padding:20px";
    modal.onclick = function(){ modal.classList.remove("show"); };
    modal.innerHTML = `
      <div onclick="event.stopPropagation()" style="background:var(--card);border:1px solid var(--card-b);border-radius:22px;padding:24px;text-align:center;max-width:380px;width:100%;box-shadow:0 24px 70px rgba(0,0,0,.6)">
        <div style="font-size:14px;font-weight:800;color:var(--t1);margin-bottom:16px;display:flex;align-items:center;justify-content:center;gap:8px">
          <i class="ti ti-qrcode" style="color:var(--accent2)"></i>
          <span id="qr-modal-panel-title">QR</span>
        </div>
        <div style="background:#fff;border-radius:14px;padding:14px;display:inline-block;margin-bottom:16px;box-shadow:0 8px 24px rgba(0,0,0,.25)">
          <div id="qr-modal-panel-canvas" style="width:280px;height:280px"></div>
        </div>
        <button onclick="document.getElementById('qr-modal-panel').classList.remove('show')" style="width:100%;padding:11px;border-radius:12px;background:var(--accent-d);border:1px solid var(--card-b);color:var(--t1);font-weight:700;font-family:inherit;cursor:pointer;font-size:12.5px">
          Close
        </button>
      </div>
    `;
    document.body.appendChild(modal);
    const style = document.createElement("style");
    style.textContent = "#qr-modal-panel.show{display:flex!important}";
    document.head.appendChild(style);
  }
  document.getElementById("qr-modal-panel-title").textContent = title || "QR Code";
  buildStyledQR(link, "qr-modal-panel-canvas", 280);
  modal.classList.add("show");
}
let allSubsRaw=[];
let connectionSessions=[];
let connectionSummary={};
let connectionRequestSequence=0;
let connectionLastSuccessAt=0;

function connectionDurationSeconds(value){
  const stamp=Date.parse(value||'');
  return Number.isFinite(stamp)?Math.max(0,Math.floor((Date.now()-stamp)/1000)):0;
}
function connectionDurationLabel(seconds){
  if(seconds<60)return seconds+' seconds';
  if(seconds<3600)return Math.floor(seconds/60)+' minutes';
  const hours=Math.floor(seconds/3600),mins=Math.floor((seconds%3600)/60);
  return mins?hours+'h '+mins+'m':hours+' hours';
}
function connectionProtocolFamily(value){
  const p=String(value||'').toLowerCase();
  if(p.includes('shadowsocks'))return 'shadowsocks';
  if(p.includes('trojan'))return 'trojan';
  if(p.includes('vmess'))return 'vmess';
  if(p.includes('xhttp'))return 'xhttp';
  if(p.includes('vless'))return 'vless';
  return 'unknown';
}
function renderConns(){
  const grid=document.getElementById('conns-grid');
  const empty=document.getElementById('conns-empty');
  if(!grid||!empty)return;
  const query=(document.getElementById('conns-search')?.value||'').trim().toLowerCase();
  const protocol=document.getElementById('conns-protocol-filter')?.value||'all';
  const sort=document.getElementById('conns-sort')?.value||'recent';
  let rows=connectionSessions.filter(c=>{
    const family=connectionProtocolFamily(c.protocol||c.transport);
    if(protocol!=='all'&&family!==protocol)return false;
    if(!query)return true;
    const haystack=[c.label,c.profile_label,c.ip,c.protocol,c.transport,c.inbound_id].join(' ').toLowerCase();
    return haystack.includes(query);
  });
  rows.sort((a,b)=>{
    if(sort==='longest')return connectionDurationSeconds(b.connected_at)-connectionDurationSeconds(a.connected_at);
    if(sort==='account-usage')return (Number(b.user_usage_percent)||0)-(Number(a.user_usage_percent)||0);
    if(sort==='session-traffic')return (Number(b.bytes)||0)-(Number(a.bytes)||0);
    return (Date.parse(b.connected_at||'')||0)-(Date.parse(a.connected_at||'')||0);
  });

  const count=document.getElementById('conns-visible-count');
  if(count)count.textContent=rows.length+' / '+connectionSessions.length+' sessions';
  if(!connectionSessions.length){
    grid.innerHTML='';
    empty.style.display='block';
    document.getElementById('conns-empty-title').textContent='No active connections';
    document.getElementById('conns-empty-sub').textContent='Sessions appear here as clients connect. Account usage remains saved when a session closes.';
    return;
  }
  if(!rows.length){
    grid.innerHTML='';
    empty.style.display='block';
    document.getElementById('conns-empty-title').textContent='No matching sessions';
    document.getElementById('conns-empty-sub').textContent='Try a different search term or protocol filter.';
    return;
  }
  empty.style.display='none';
  grid.innerHTML=rows.map(c=>{
    const ip=String(c.ip||'Unknown');
    const label=String(c.label||'Unknown user');
    const profileLabel=String(c.profile_label||c.inbound_id||'Profile');
    const proto=String(c.protocol||c.transport||'unknown');
    const sessionBytes=Math.max(0,Number(c.bytes)||0);
    const sessionBytesLabel=fmtB(sessionBytes);
    const used=Math.max(0,Number(c.user_used_bytes)||0);
    const limit=Math.max(0,Number(c.user_limit_bytes)||0);
    const usedLabel=c.user_used_fmt||fmtB(used);
    const limitLabel=limit>0?(c.user_limit_fmt||fmtB(limit)):'Unlimited';
    const remaining=Math.max(0,Number(c.user_remaining_bytes)||0);
    const percent=limit>0?Math.min(100,Math.max(0,Number(c.user_usage_percent??(used/limit*100))||0)):0;
    const percentLabel=Math.round(percent);
    const usageTone=percent>=90?'critical':'';
    const usageText=limit>0?usedLabel+' of '+limitLabel+' · '+percentLabel+'% used':usedLabel+' used · unlimited quota';
    const remainingText=limit>0?fmtB(remaining)+' remaining':'Unlimited';
    const dur=connectionDurationLabel(connectionDurationSeconds(c.connected_at));
    const connectedAt=Date.parse(c.connected_at||'');
    const connectedText=Number.isFinite(connectedAt)?new Date(connectedAt).toLocaleString():'—';
    const sessionsForUser=Math.max(1,Number(c.user_connection_count)||1);
    const userIps=Math.max(1,Number(c.user_connected_ips)||1);
    const ipLimit=Math.max(0,Number(c.user_ip_limit)||0);
    return '<article class="conn-card-v2">' +
      '<div class="conn-card-v2-top">' +
        '<div class="conn-avatar"><i class="ti ti-device-desktop"></i></div>' +
        '<div class="conn-card-v2-id">' +
          '<div class="conn-ip-v2">'+esc(ip)+' <button class="conn-ip-copy" type="button" data-copy-conn-ip="'+esc(ip)+'" title="Copy IP" aria-label="Copy IP"><i class="ti ti-copy"></i></button></div>' +
          '<div class="conn-label-v2">'+esc(label)+' · '+esc(profileLabel)+'</div>' +
        '</div>' +
        '<span class="conn-status-pill"><span class="dot dg pulse"></span> LIVE</span>' +
      '</div>' +
      '<div class="conn-card-v2-divider"></div>' +
      '<div class="conn-card-v2-body">' +
        '<div class="conn-session-meta">'+protoBadge(proto)+'<span>'+sessionsForUser+' user session(s)</span><span>'+userIps+'/'+(ipLimit||'∞')+' IPs</span></div>' +
        '<section class="conn-account-usage">' +
          '<div class="conn-account-head"><span><i class="ti ti-database"></i> Account traffic used</span><strong>'+esc(usedLabel)+' <small>/ '+esc(limitLabel)+'</small></strong></div>' +
          '<div class="conn-account-track '+(limit>0?'':'unlimited')+'" role="progressbar" aria-label="Account quota usage" aria-valuemin="0" aria-valuemax="100" aria-valuenow="'+(limit>0?percentLabel:0)+'" aria-valuetext="'+esc(usageText)+'"><span class="conn-account-fill '+usageTone+'" style="width:'+percent+'%"></span></div>' +
          '<div class="conn-account-foot"><span>'+(limit>0?'Quota usage':'Unlimited quota')+'</span><strong>'+(limit>0?percentLabel+'%':'∞')+'</strong><span>'+esc(remainingText)+'</span></div>' +
        '</section>' +
        '<div class="conn-stat-row">' +
          '<div class="conn-stat-box"><div class="conn-stat-icon"><i class="ti ti-transfer"></i></div><div><div class="conn-stat-text-label">This session</div><div class="conn-stat-text-val">'+esc(sessionBytesLabel)+'</div></div></div>' +
          '<div class="conn-stat-box"><div class="conn-stat-icon time"><i class="ti ti-clock"></i></div><div><div class="conn-stat-text-label">Connected for</div><div class="conn-stat-text-val">'+esc(dur)+'</div></div></div>' +
        '</div>' +
        '<div class="conn-session-footer"><span><i class="ti ti-calendar-time"></i> '+esc(connectedText)+'</span><span>Session traffic may reset on reconnect</span></div>' +
      '</div>' +
    '</article>';
  }).join('');
  grid.querySelectorAll('[data-copy-conn-ip]').forEach(button=>{
    button.addEventListener('click',()=>{
      const value=button.getAttribute('data-copy-conn-ip')||'';
      navigator.clipboard.writeText(value).then(()=>toast('IP copied','ok')).catch(()=>toast('Could not copy IP','err'));
    });
  });
}
async function loadConns(){
  const requestId=++connectionRequestSequence;
  try{
    const r=await authF('/api/connections');
    if(!r.ok)throw new Error('Could not load live connections');
    const d=await r.json();
    if(requestId!==connectionRequestSequence)return;

    connectionSessions=Array.isArray(d.sessions)?d.sessions:(d.connections||[]).map((c,index)=>({
      connection_id:'legacy-'+index,uuid:'',user_id:'',label:c.label||'Unknown',
      profile_label:'',ip:c.ip,protocol:(c.transports||[])[0]||'unknown',
      transport:(c.transports||[])[0]||'unknown',connected_at:c.connected_at,
      bytes:Number(c.bytes)||0,bytes_fmt:c.bytes_fmt||fmtB(Number(c.bytes)||0),
      user_used_bytes:0,user_limit_bytes:0,user_used_fmt:'0 B',user_limit_fmt:'Unlimited'
    }));
    connectionSummary=d||{};
    const sessions=connectionSessions;
    const activeSessions=Number(d.raw_count??sessions.length)||0;
    const activeUsers=Number(d.active_users??new Set(sessions.map(s=>s.user_id).filter(Boolean)).size)||0;
    const totalBytes=Number(d.total_session_bytes??sessions.reduce((sum,s)=>sum+(Number(s.bytes)||0),0))||0;
    const uniqueIps=Number(d.count??new Set(sessions.map(s=>s.ip)).size)||0;
    const durations=sessions.map(s=>connectionDurationSeconds(s.connected_at));
    const avgSec=durations.length?Math.floor(durations.reduce((a,b)=>a+b,0)/durations.length):0;
    document.getElementById('conns-live').innerHTML='<span class="dot dg pulse"></span> '+activeSessions+' live sessions';
    document.getElementById('ch-count').textContent=activeSessions;
    document.getElementById('ch-users').textContent=activeUsers;
    document.getElementById('ch-traffic').textContent=fmtB(totalBytes);
    document.getElementById('ch-avgdur').textContent=activeSessions?connectionDurationLabel(avgSec):'—';
    document.getElementById('ch-uniq').textContent=uniqueIps;
    connectionLastSuccessAt=Date.now();
    const updated=document.getElementById('conns-last-updated');
    if(updated)updated.textContent='Updated '+new Date(connectionLastSuccessAt).toLocaleTimeString();
    renderConns();
  }catch(e){
    if(requestId!==connectionRequestSequence)return;
    const live=document.getElementById('conns-live');
    if(live)live.textContent=connectionLastSuccessAt?'Showing last successful snapshot':'Connection data unavailable';
    const updated=document.getElementById('conns-last-updated');
    if(updated&&connectionLastSuccessAt)updated.textContent='Update failed · last good data kept';
    console.warn('Connections refresh failed:',e);
  }
}
async function fetchDefaultClientLink(){
  try{const r=await authF('/api/links'),d=await r.json();const links=d.links||[];const def=links.find(l=>l.limit_bytes===0&&l.active&&!l.expired)||links.find(l=>l.active&&!l.expired)||links[0];document.getElementById('default-client-main').textContent=def?(def.client_link||def.vless_link):'No client profiles yet';}catch(e){}
}
function cpText(id){navigator.clipboard.writeText(document.getElementById(id).textContent).then(()=>toast('Copied ✓','ok'))}
function qrFor(id){
  const el = document.getElementById(id);
  if(el) showQR(el.textContent, "Default Link");
}
function refreshAll(){fetchStats();fetchSys();fetchDefaultClientLink();loadServerInfo();loadInbounds();loadLinks();if(document.getElementById('pg-connections').classList.contains('on'))loadConns();if(document.getElementById('pg-logs').classList.contains('on')){loadActivity();loadErrs();}toast('Refreshed','ok')}
async function loadAccount(){
  try{
    const r=await authF('/api/account');
    if(!r.ok)return;
    const d=await r.json();
    const el=document.getElementById('cp-current-user');
    if(el)el.value=d.username||'';
  }catch(e){}
}
async function changeCredentials(){
  const currentUser=document.getElementById('cp-current-user').value.trim();
  const currentPassword=document.getElementById('cp-current-password').value;
  const newUser=document.getElementById('cp-new-user').value.trim();
  const newPassword=document.getElementById('cp-new-password').value;
  const confirmPassword=document.getElementById('cp-confirm-password').value;
  const submit=document.getElementById('cp-save');
  if(!currentUser){toast('Enter your current username','err');return}
  if(!currentPassword){toast('Enter your current password','err');return}
  if(!newUser){toast('Enter a new username','err');return}
  if(newUser.length<3||newUser.length>32){toast('Username must be 3–32 characters','err');return}
  if(/\s/.test(newUser)){toast('Username cannot contain spaces','err');return}
  if(newPassword.length<8){toast('New password must be at least 8 characters','err');return}
  if(!/[A-Za-z]/.test(newPassword)||!/[0-9]/.test(newPassword)){toast('New password must contain a letter and a number','err');return}
  if(newPassword!==confirmPassword){toast('New passwords do not match','err');return}
  if(submit)submit.disabled=true;
  try{
    const r=await authF('/api/change-credentials',{
      method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({
        current_username:currentUser,
        current_password:currentPassword,
        new_username:newUser,
        new_password:newPassword
      })
    });
    const d=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(d.detail||'Credential update failed');
    toast('Admin credentials updated ✓','ok');
    document.getElementById('cp-current-user').value=d.username||newUser;
    ['cp-current-password','cp-new-user','cp-new-password','cp-confirm-password'].forEach(id=>{
      const field=document.getElementById(id);if(field)field.value='';
    });
    checkPwStrength('');
  }catch(e){toast('✗ '+e.message,'err')}
  finally{if(submit)submit.disabled=false}
}
async function changePw(){ return changeCredentials(); }
function togglePwField(id,btn){
  const inp=document.getElementById(id);
  const icon=btn.querySelector('i');
  const toText=inp.type==='password';
  inp.type=toText?'text':'password';
  icon.className='ti '+(toText?'ti-eye-off':'ti-eye');
}
function checkPwStrength(val){
  const segs=document.querySelectorAll('#pw-strength-bar .pw-strength-seg');
  const label=document.getElementById('pw-strength-label');
  const reqLen=document.getElementById('req-len'),reqNum=document.getElementById('req-num'),reqCase=document.getElementById('req-case');
  const hasLen=val.length>=8,hasNum=/[0-9]/.test(val),hasCase=/[A-Za-z]/.test(val),hasLong=val.length>=12;
  reqLen.classList.toggle('met',hasLen);
  reqNum.classList.toggle('met',hasNum);
  reqCase.classList.toggle('met',hasCase);
  let score=0;if(hasLen)score++;if(hasNum)score++;if(hasCase)score++;if(hasLong)score++;
  const colors=['#EF4444','#F59E0B','#3B82F6','#10B981'],labels=['Very weak','Weak','Good','Strong'];
  segs.forEach((s,i)=>{s.style.background=i<score?colors[Math.max(0,score-1)]:'rgba(100,116,139,.2)'});
  if(val.length===0){label.innerHTML='<i class="ti ti-shield"></i> Password strength';return}
  label.innerHTML=`<i class="ti ti-shield-check" style="color:${colors[Math.max(0,score-1)]}"></i> ${labels[Math.max(0,score-1)]}`;
}
function makeGradient(ctx,color1,color2){
  const g=ctx.createLinearGradient(0,0,0,260);
  g.addColorStop(0,color1);g.addColorStop(1,color2);
  return g;
}
function initCharts(){
  const c1=document.getElementById('ch1').getContext('2d');
  const grad1=makeGradient(c1,'rgba(59,130,246,.38)','rgba(59,130,246,0)');
  const opts={
    responsive:true,maintainAspectRatio:false,
    interaction:{mode:'index',intersect:false},
    plugins:{
      legend:{display:false},
      tooltip:{
        backgroundColor:'rgba(13,27,46,.96)',borderColor:'rgba(59,130,246,.3)',borderWidth:1,
        titleColor:'#E8F4FF',bodyColor:'#7BAED4',padding:11,cornerRadius:10,displayColors:false,
        titleFont:{family:'Vazirmatn',size:11,weight:'700'},bodyFont:{family:'Vazirmatn',size:11},
        callbacks:{label:v=>`${v.parsed.y.toFixed(2)} MB`}
      }
    },
    scales:{
      x:{grid:{display:false},border:{display:false},ticks:{color:'#3D6B8E',font:{size:9,family:'Vazirmatn'},maxRotation:0}},
      y:{beginAtZero:true,suggestedMax:1,grace:'20%',grid:{color:'rgba(59,130,246,.06)'},border:{display:false},ticks:{color:'#3D6B8E',font:{size:9,family:'Vazirmatn'},maxTicksLimit:6,callback:v=>{if(v>=1024)return (v/1024).toFixed(1)+' GB';if(v>=1)return v+' MB';return (v*1024).toFixed(0)+' KB'}}}
    },
    elements:{line:{capBezierPoints:true}}
  };
  const ds1={label:'MB',data:[],borderColor:'#60A5FA',backgroundColor:grad1,fill:true,tension:.42,pointRadius:3,pointBackgroundColor:'#60A5FA',pointBorderColor:'#fff',pointBorderWidth:1.5,pointHoverRadius:6,pointHoverBackgroundColor:'#3B82F6',pointHoverBorderColor:'#fff',pointHoverBorderWidth:2,borderWidth:3};
  ch1=new Chart(document.getElementById('ch1'),{type:'line',data:{labels:[],datasets:[ds1]},options:opts});

  function makeGradientV2(ctx,c1,c2,c3){
    const g=ctx.createLinearGradient(0,0,0,320);
    g.addColorStop(0,c1);g.addColorStop(.6,c2);g.addColorStop(1,c3);
    return g;
  }
  const c3ctx=document.getElementById('ch3').getContext('2d');
  const gradFill3=makeGradientV2(c3ctx,'rgba(59,130,246,.45)','rgba(59,130,246,.08)','rgba(59,130,246,0)');
  ch3=new Chart(document.getElementById('ch3'),{
    type:'line',
    data:{labels:[],datasets:[
      {label:'Usage',data:[],borderColor:'#60A5FA',backgroundColor:gradFill3,fill:true,tension:.45,pointRadius:0,pointHoverRadius:7,pointHoverBackgroundColor:'#fff',pointHoverBorderColor:'#3B82F6',pointHoverBorderWidth:3,borderWidth:3,order:2},
      {label:'Average',data:[],borderColor:'#F59E0B',borderDash:[6,5],borderWidth:1.6,pointRadius:0,fill:false,tension:0,order:1}
    ]},
    options:{
      responsive:true,maintainAspectRatio:false,
      interaction:{mode:'index',intersect:false},
      plugins:{
        legend:{display:false},
        tooltip:{
          backgroundColor:'rgba(13,27,46,.97)',borderColor:'rgba(59,130,246,.35)',borderWidth:1,
          titleColor:'#E8F4FF',bodyColor:'#9DC3E8',padding:13,cornerRadius:12,displayColors:true,boxPadding:4,
          titleFont:{family:'Vazirmatn',size:11.5,weight:'700'},bodyFont:{family:'Vazirmatn',size:11},
          callbacks:{label:v=>` ${v.dataset.label}: ${v.parsed.y.toFixed(2)} MB`}
        }
      },
      scales:{
        x:{grid:{display:false},border:{display:false},ticks:{color:'#3D6B8E',font:{size:9.5,family:'Vazirmatn'},maxRotation:0}},
        y:{beginAtZero:true,suggestedMax:1,grace:'20%',grid:{color:'rgba(59,130,246,.05)'},border:{display:false},ticks:{color:'#3D6B8E',font:{size:9.5,family:'Vazirmatn'},maxTicksLimit:6,callback:v=>{if(v>=1024)return (v/1024).toFixed(1)+' GB';if(v>=1)return v+' MB';return (v*1024).toFixed(0)+' KB'}}}
      }
    }
  });

  ch2=new Chart(document.getElementById('ch2'),{
    type:'doughnut',
    data:{labels:['VLESS · WS','VMess · WS','Trojan · WS','Shadowsocks · WS'],datasets:[{
      data:[0,0,0,0],
      backgroundColor:['#3B82F6','#06B6D4','#F59E0B','#10B981'],
      borderColor:'transparent',
      borderWidth:0,hoverOffset:8,borderRadius:4,spacing:3
    }]},
    options:{
      responsive:true,maintainAspectRatio:false,cutout:'68%',
      layout:{padding:{bottom:4}},
      plugins:{
        legend:{position:'bottom',labels:{color:getComputedStyle(document.documentElement).getPropertyValue('--t2').trim()||'#8DB8C7',font:{size:10,family:'Vazirmatn'},padding:12,usePointStyle:true,pointStyle:'circle'}},
        tooltip:{backgroundColor:'rgba(13,27,46,.96)',borderColor:'rgba(59,130,246,.3)',borderWidth:1,padding:10,cornerRadius:10,bodyFont:{family:'Vazirmatn'},titleFont:{family:'Vazirmatn'}}
      }
    }
  });

  /* ✅═══════════════ CHART RESIZE ENGINE v2 ═══════════════✅
     مشکل: Chart.js داخل CSS Grid عرض اشتباه می‌گرفت
     راه‌حل: ResizeObserver روی والد canvas (نه window)
     ═══════════════════════════════════════════════════════════ */
  (function bindChartResize(){
    function safeResize(){
      try{
        [ch1, ch2, ch3].forEach(function(c){ if(c && typeof c.resize === 'function') c.resize(); });
      }catch(e){}
    }

    /* ۱. اندازه‌گیری اولیه — بعد از اینکه layout نهایی شد */
    requestAnimationFrame(function(){
      setTimeout(safeResize, 100);
      setTimeout(safeResize, 350);   /* ← دوباره، برای اطمینان از فونت‌ها */
      setTimeout(safeResize, 800);   /* ← دوباره، برای اطمینان از CDN */
    });

    /* ۲. ResizeObserver روی والد هر canvas — این هسته‌ی راه‌حل */
    if(window.ResizeObserver){
      const containers = [
        document.getElementById('ch1')?.parentElement,
        document.getElementById('ch2')?.parentElement,
        document.getElementById('ch3')?.parentElement
      ].filter(Boolean);

      const ro = new ResizeObserver(function(){
        /* debounce برای جلوگیری از رندر مکرر */
        clearTimeout(window.__omidChartROTimer);
        window.__omidChartROTimer = setTimeout(safeResize, 80);
      });

      containers.forEach(function(el){ ro.observe(el); });
      window.__omidChartRO = ro;   /* نگه‌داشتن برای دیباگ */
    }

    /* ۳. fallback: window resize (برای مرورگرهای قدیمی) */
    if(!window.__omidChartWinResize){
      window.__omidChartWinResize = true;
      let __rt;
      window.addEventListener('resize', function(){
        clearTimeout(__rt);
        __rt = setTimeout(safeResize, 120);
      });
    }

    /* ۴. آپدیت نهایی وقتی تب دوباره Activated */
    if(!window.__omidChartVisBound){
      window.__omidChartVisBound = true;
      document.addEventListener('visibilitychange', function(){
        if(!document.hidden) setTimeout(safeResize, 200);
      });
    }
  })();
}
/* ══════ Telegram Bot Panel ══════ */
function tgToggleToken(){
  const inp=document.getElementById('tg-token');
  const icon=document.getElementById('tg-token-eye');
  const toText=inp.type==='password';
  inp.type=toText?'text':'password';
  icon.className='ti '+(toText?'ti-eye-off':'ti-eye');
}

function tgShowResult(msg,type){
  const el=document.getElementById('tg-result');
  const icons={ok:'ti-circle-check',err:'ti-alert-circle',wait:'ti-loader-2'};
  el.className='tg-result '+type;
  el.innerHTML=`<i class="ti ${icons[type]||'ti-info-circle'}" ${type==='wait'?'style="animation:spin 1s linear infinite"':''}></i> ${msg}`;
  el.style.display='flex';
}

async function tgLoad(){
  try{
    const r=await authF('/api/telegram');
    const d=await r.json();
    document.getElementById('tg-token').value=d.bot_token||'';
    document.getElementById('tg-admins').value=d.admin_ids||'';
    const led=document.getElementById('tg-hero-led');
    const badge=document.getElementById('tg-status-badge');
    if(d.running){
      led.className='tg-hero-status on';
      badge.innerHTML='<span style="color:var(--green-t)">● Online & Running</span>';
    }else if(d.enabled){
      led.className='tg-hero-status off';
      badge.innerHTML='<span style="color:var(--amber-t)">● Stopped (token saved)</span>';
    }else{
      led.className='tg-hero-status off';
      badge.innerHTML='<span style="color:var(--t3)">● Inactive</span>';
    }
  }catch(e){console.error(e)}
}

async function tgTest(){
  const token=document.getElementById('tg-token').value.trim();
  if(!token){tgShowResult('Enter the token','err');return}
  tgShowResult('Testing...','wait');
  try{
    const r=await authF('/api/telegram/test',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({bot_token:token})});
    const d=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(d.detail||'Error');
    tgShowResult('✓ Token is valid · Bot: @'+d.bot_username,'ok');
  }catch(e){tgShowResult('✗ '+e.message,'err')}
}

async function tgSave(){
  const token=document.getElementById('tg-token').value.trim();
  const admins=document.getElementById('tg-admins').value.trim();
  if(!token){tgShowResult('Token is required','err');return}
  if(!admins){tgShowResult('Enter at least one Admin ID','err');return}
  tgShowResult('Saving and starting bot...','wait');
  try{
    const r=await authF('/api/telegram',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({bot_token:token,admin_ids:admins})});
    const d=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(d.detail||'Error');
    tgShowResult('✓ Bot started'+(d.bot_username?' · @'+d.bot_username:''),'ok');
    tgLoad();
  }catch(e){tgShowResult('✗ '+e.message,'err')}
}

async function tgStop(){
  if(!confirm('Stop the bot? (token will be saved)'))return;
  tgShowResult('Stopping...','wait');
  try{
    const r=await authF('/api/telegram/stop',{method:'POST'});
    if(!r.ok)throw new Error('Error');
    tgShowResult('✓ Bot stopped','ok');
    tgLoad();
  }catch(e){tgShowResult('✗ Failed to stop','err')}
}
let ws;
function wsLog(c,m){const l=document.getElementById('ws-log'),p=document.createElement('p');const colors={ok:'#34D399',err:'#F87171',info:'#7BAED4',sent:'#FCD34D'};p.style.color=colors[c]||'#fff';p.textContent='['+new Date().toLocaleTimeString('en-US')+'] '+m;l.appendChild(p);l.scrollTop=l.scrollHeight}
function wsConn(){const u=document.getElementById('ws-uuid').value.trim();if(!u){toast('Enter UUID','err');return}const url=(location.protocol==='https:'?'wss':'ws')+'://'+location.host+'/ws/'+u;wsLog('info','Connected: '+url);ws=new WebSocket(url);ws.onopen=()=>wsLog('ok','✓ Connected - Valid UUID');ws.onerror=()=>wsLog('err','✗ Error - Invalid or inactive UUID');ws.onmessage=m=>wsLog('info','Received '+(m.data.size||m.data.length)+' byte');ws.onclose=e=>wsLog('err','Closed ('+e.code+')'+(e.code===1008?' - Access denied':''))}
function wsSend(){const m=document.getElementById('ws-msg').value;if(!m||!ws||ws.readyState!==1)return;ws.send(m);wsLog('sent','Sent: '+m);document.getElementById('ws-msg').value=''}
function wsDisc(){if(ws)ws.close()}
/* ═════════ SERVER IP + LOCATION ═════════ */
let __serverInfo = null;
function serverFlagUrls(countryCode){
  const cc = String(countryCode || '').trim().toLowerCase();
  if(!cc || !/^[a-z]{2}$/.test(cc)) return [];
  // SVG برای بهترین وضوح؛ PNG بزرگ به‌Title fallback
  return [
    `https://flagcdn.com/${cc}.svg`,
    `https://flagcdn.com/w320/${cc}.png`,
    `https://flagcdn.com/w160/${cc}.png`
  ];
}
function setServerFlag(imgId, countryCode, fallbackEmoji='🌐'){
  const img = document.getElementById(imgId);
  if(!img) return;
  const urls = serverFlagUrls(countryCode);
  const wrap = img.parentElement;
  if(!urls.length){
    img.removeAttribute('src');
    img.style.display='none';
    if(wrap) wrap.textContent = fallbackEmoji;
    return;
  }
  let idx = 0;
  img.style.display='block';
  img.onload=()=>{img.style.display='block'};
  img.onerror=()=>{
    idx++;
    if(idx < urls.length){
      img.src = urls[idx];
      return;
    }
    img.removeAttribute('src');
    img.style.display='none';
    if(wrap) wrap.textContent = fallbackEmoji;
  };
  img.src = urls[0];
}
async function loadServerInfo(){
  try{
    const r = await authF('/api/server-info');
    const d = await r.json();
    if(d.error){ 
      const b = document.getElementById('server-ip-text');
      if(b) b.textContent = '—';
      return;
    }
    __serverInfo = d;
    const isEnNow = typeof uiLang !== 'undefined' && uiLang === 'en';
    const ipTitle = isEnNow ? 'Server IP' : 'Server IP';
    const ipBadge = document.getElementById('server-ip-badge');
    const ipFlag = document.getElementById('server-ip-flag');
    if(ipBadge) ipBadge.title = ipTitle;
    if(ipFlag) ipFlag.title = ipTitle;
    // Dashboard: فقط پرچم تصویری + IP
    const txt = document.getElementById('server-ip-text');
    if(txt) txt.textContent = d.ip || '—';
    setServerFlag('server-ip-flag', d.country_code, d.flag || '🌐');

    // Settings: اطلاعات کامل IP و لوکیشن — متن‌ها با زبان فعلی PANEL هماهنگ می‌شوند.
    const full = document.getElementById('srv-info-full');
    if(full){
      const isEn = typeof uiLang !== 'undefined' && uiLang === 'en';
      const ip = esc(d.ip || '—');

      // ترجمه‌ی جغرافیایی در حالت فارسی؛ نام ISP / Org / ASN دست‌نخورده می‌ماند.
      // نام کشورها از CLDR به‌صورت کامل نگه‌داری می‌شوند و نام شهرها از timezone
      // در صورت امکان به فارسی برمی‌گردند؛ در غیر این صورت مقدار اصلی حفظ می‌شود.
      const FA_COUNTRIES = {
        "AC": "جزایر آسنسیون",
        "AD": "آندورا",
        "AE": "امارات متحدهٔ عربی",
        "AF": "افغانستان",
        "AG": "آنتیگوا و باربودا",
        "AI": "آنگویلا",
        "AL": "آلبانی",
        "AM": "ارمنستان",
        "AO": "آنگولا",
        "AQ": "جنوبگان",
        "AR": "آرژانتین",
        "AS": "ساموآی امریکا",
        "AT": "اتریش",
        "AU": "استرالیا",
        "AW": "آروبا",
        "AX": "جزایر آلاند",
        "AZ": "جمهوری آذربایجان",
        "BA": "بوسنی و هرزگوین",
        "BB": "باربادوس",
        "BD": "بنگلادش",
        "BE": "بلژیک",
        "BF": "بورکینافاسو",
        "BG": "بلغارستان",
        "BH": "بحرین",
        "BI": "بوروندی",
        "BJ": "بنین",
        "BL": "سن بارتلمی",
        "BM": "برمودا",
        "BN": "برونئی",
        "BO": "بولیوی",
        "BQ": "جزایر کارائیب هلند",
        "BR": "برزیل",
        "BS": "باهاما",
        "BT": "بوتان",
        "BV": "جزیرهٔ بووه",
        "BW": "بوتسوانا",
        "BY": "بلاروس",
        "BZ": "بلیز",
        "CA": "کانادا",
        "CC": "جزایر کوکوس",
        "CD": "کنگو - کینشاسا",
        "CF": "جمهوری افریقای مرکزی",
        "CG": "کنگو - برازویل",
        "CH": "سوئیس",
        "CI": "ساحل عاج",
        "CK": "جزایر کوک",
        "CL": "شیلی",
        "CM": "کامرون",
        "CN": "چین",
        "CO": "کلمبیا",
        "CP": "جزایر کلیپرتون",
        "CR": "کاستاریکا",
        "CU": "کوبا",
        "CV": "کیپ\u200cورد",
        "CW": "کوراسائو",
        "CX": "جزیرهٔ کریسمس",
        "CY": "قبرس",
        "CZ": "چک",
        "DE": "آلمان",
        "DG": "دیه\u200cگو گارسیا",
        "DJ": "جیبوتی",
        "DK": "دانمارک",
        "DM": "دومینیکا",
        "DO": "جمهوری دومینیکن",
        "DZ": "الجزایر",
        "EA": "سبته و ملیله",
        "EC": "اکوادور",
        "EE": "استونی",
        "EG": "مصر",
        "EH": "صحرای غربی",
        "ER": "اریتره",
        "ES": "اسپانیا",
        "ET": "اتیوپی",
        "EU": "اتحادیهٔ اروپا",
        "EZ": "منطقهٔ یورو",
        "FI": "فنلاند",
        "FJ": "فیجی",
        "FK": "جزایر فالکلند",
        "FM": "میکرونزی",
        "FO": "جزایر فارو",
        "FR": "فرانسه",
        "GA": "گابن",
        "GB": "بریتانیا",
        "GD": "گرنادا",
        "GE": "گرجستان",
        "GF": "گویان فرانسه",
        "GG": "گرنزی",
        "GH": "غنا",
        "GI": "جبل\u200cالطارق",
        "GL": "گرینلند",
        "GM": "گامبیا",
        "GN": "گینه",
        "GP": "گوادلوپ",
        "GQ": "گینهٔ استوایی",
        "GR": "یونان",
        "GS": "جورجیای جنوبی و جزایر ساندویچ جنوبی",
        "GT": "گواتمالا",
        "GU": "گوام",
        "GW": "گینهٔ بیسائو",
        "GY": "گویان",
        "HK": "هنگ\u200cکنگ، منطقهٔ ویژهٔ اداری چین",
        "HM": "هرد و جزایر مک\u200cدونالد",
        "HN": "هندوراس",
        "HR": "کرواسی",
        "HT": "هائیتی",
        "HU": "مجارستان",
        "IC": "جزایر قناری",
        "ID": "اندونزی",
        "IE": "ایرلند",
        "IL": "اسرائیل",
        "IM": "جزیرهٔ من",
        "IN": "هند",
        "IO": "قلمرو بریتانیا در اقیانوس هند",
        "IQ": "عراق",
        "IR": "ایران",
        "IS": "ایسلند",
        "IT": "ایتالیا",
        "JE": "جرزی",
        "JM": "جامائیکا",
        "JO": "اردن",
        "JP": "ژاپن",
        "KE": "کنیا",
        "KG": "قرقیزستان",
        "KH": "کامبوج",
        "KI": "کیریباتی",
        "KM": "کومور",
        "KN": "سنت کیتس و نویس",
        "KP": "کرهٔ شمالی",
        "KR": "کرهٔ جنوبی",
        "KW": "کویت",
        "KY": "جزایر کِیمن",
        "KZ": "قزاقستان",
        "LA": "لائوس",
        "LB": "لبنان",
        "LC": "سنت لوسیا",
        "LI": "لیختن\u200cاشتاین",
        "LK": "سری\u200cلانکا",
        "LR": "لیبریا",
        "LS": "لسوتو",
        "LT": "لیتوانی",
        "LU": "لوکزامبورگ",
        "LV": "لتونی",
        "LY": "لیبی",
        "MA": "مراکش",
        "MC": "موناکو",
        "MD": "مولداوی",
        "ME": "مونته\u200cنگرو",
        "MF": "سنت مارتین",
        "MG": "ماداگاسکار",
        "MH": "جزایر مارشال",
        "MK": "مقدونیهٔ شمالی",
        "ML": "مالی",
        "MM": "میانمار (برمه)",
        "MN": "مغولستان",
        "MO": "ماکائو، منطقهٔ ویژهٔ اداری چین",
        "MP": "جزایر ماریانای شمالی",
        "MQ": "مارتینیک",
        "MR": "موریتانی",
        "MS": "مونت\u200cسرات",
        "MT": "مالت",
        "MU": "موریس",
        "MV": "مالدیو",
        "MW": "مالاوی",
        "MX": "مکزیک",
        "MY": "مالزی",
        "MZ": "موزامبیک",
        "NA": "نامیبیا",
        "NC": "کالدونیای جدید",
        "NE": "نیجر",
        "NF": "جزیرهٔ نورفولک",
        "NG": "نیجریه",
        "NI": "نیکاراگوئه",
        "NL": "هلند",
        "NO": "نروژ",
        "NP": "نپال",
        "NR": "نائورو",
        "NU": "نیوئه",
        "NZ": "نیوزیلند",
        "OM": "عمان",
        "PA": "پاناما",
        "PE": "پرو",
        "PF": "پلی\u200cنزی فرانسه",
        "PG": "پاپوا گینهٔ نو",
        "PH": "فیلیپین",
        "PK": "پاکستان",
        "PL": "لهستان",
        "PM": "سن پیر و میکلن",
        "PN": "جزایر پیت\u200cکرن",
        "PR": "پورتوریکو",
        "PS": "سرزمین\u200cهای فلسطینی",
        "PT": "پرتغال",
        "PW": "پالائو",
        "PY": "پاراگوئه",
        "QA": "قطر",
        "QO": "بخش\u200cهای دورافتادهٔ اقیانوسیه",
        "RE": "رئونیون",
        "RO": "رومانی",
        "RS": "صربستان",
        "RU": "روسیه",
        "RW": "رواندا",
        "SA": "عربستان سعودی",
        "SB": "جزایر سلیمان",
        "SC": "سیشل",
        "SD": "سودان",
        "SE": "سوئد",
        "SG": "سنگاپور",
        "SH": "سنت هلن",
        "SI": "اسلوونی",
        "SJ": "سوالبارد و یان ماین",
        "SK": "اسلواکی",
        "SL": "سیرالئون",
        "SM": "سان\u200cمارینو",
        "SN": "سنگال",
        "SO": "سومالی",
        "SR": "سورینام",
        "SS": "سودان جنوبی",
        "ST": "سائوتومه و پرینسیپ",
        "SV": "السالوادور",
        "SX": "سنت مارتن",
        "SY": "سوریه",
        "SZ": "اسواتینی",
        "TA": "تریستان دا کونا",
        "TC": "جزایر تورکس و کایکوس",
        "TD": "چاد",
        "TF": "سرزمین\u200cهای جنوبی فرانسه",
        "TG": "توگو",
        "TH": "تایلند",
        "TJ": "تاجیکستان",
        "TK": "توکلائو",
        "TL": "تیمور-لسته",
        "TM": "ترکمنستان",
        "TN": "تونس",
        "TO": "تونگا",
        "TR": "ترکیه",
        "TT": "ترینیداد و توباگو",
        "TV": "تووالو",
        "TW": "تایوان",
        "TZ": "تانزانیا",
        "UA": "اوکراین",
        "UG": "اوگاندا",
        "UM": "جزایر دورافتادهٔ ایالات متحده",
        "UN": "سازمان ملل متحد",
        "US": "ایالات متحده",
        "UY": "اروگوئه",
        "UZ": "ازبکستان",
        "VA": "واتیکان",
        "VC": "سنت وینسنت و گرنادین",
        "VE": "ونزوئلا",
        "VG": "جزایر ویرجین بریتانیا",
        "VI": "جزایر ویرجین ایالات متحده",
        "VN": "ویتنام",
        "VU": "وانواتو",
        "WF": "والیس و فوتونا",
        "WS": "ساموآ",
        "XA": "انگلیسی با لهجه خارجی",
        "XB": "مجازی - دوجهته",
        "XK": "کوزوو",
        "YE": "یمن",
        "YT": "مایوت",
        "ZA": "افریقای جنوبی",
        "ZM": "زامبیا",
        "ZW": "زیمبابوه",
        "ZZ": "ناحیهٔ نامشخص"
      };
      const FA_TZ_CITIES = {
        "Africa/Abidjan": "آبیجان",
        "Africa/Accra": "اکرا",
        "Africa/Addis_Ababa": "آدیس آبابا",
        "Africa/Algiers": "الجزیره",
        "Africa/Asmera": "اسمره",
        "Africa/Bamako": "باماکو",
        "Africa/Bangui": "بانگی",
        "Africa/Banjul": "بانجول",
        "Africa/Bissau": "بیسائو",
        "Africa/Blantyre": "بلانتیره",
        "Africa/Brazzaville": "برازویل",
        "Africa/Bujumbura": "بوجومبورا",
        "Africa/Cairo": "قاهره",
        "Africa/Casablanca": "کازابلانکا",
        "Africa/Ceuta": "سبته",
        "Africa/Conakry": "کوناکری",
        "Africa/Dakar": "داکار",
        "Africa/Dar_es_Salaam": "دارالسلام",
        "Africa/Djibouti": "جیبوتی",
        "Africa/Douala": "دوآلا",
        "Africa/El_Aaiun": "العیون",
        "Africa/Freetown": "فری‌تاون",
        "Africa/Gaborone": "گابورون",
        "Africa/Harare": "هراره",
        "Africa/Johannesburg": "ژوهانسبورگ",
        "Africa/Juba": "جوبا",
        "Africa/Kampala": "کامپالا",
        "Africa/Khartoum": "خارطوم",
        "Africa/Kigali": "کیگالی",
        "Africa/Kinshasa": "کینشاسا",
        "Africa/Lagos": "لاگوس",
        "Africa/Libreville": "لیبرویل",
        "Africa/Lome": "لومه",
        "Africa/Luanda": "لواندا",
        "Africa/Lubumbashi": "لوبومباشی",
        "Africa/Lusaka": "لوزاکا",
        "Africa/Malabo": "مالابو",
        "Africa/Maputo": "ماپوتو",
        "Africa/Maseru": "ماسرو",
        "Africa/Mbabane": "مبابانه",
        "Africa/Mogadishu": "موگادیشو",
        "Africa/Monrovia": "مونروویا",
        "Africa/Nairobi": "نایروبی",
        "Africa/Ndjamena": "انجامنا",
        "Africa/Niamey": "نیامی",
        "Africa/Nouakchott": "نوآکشوت",
        "Africa/Ouagadougou": "اوآگادوگو",
        "Africa/Porto-Novo": "پورتو نووو",
        "Africa/Sao_Tome": "سائوتومه",
        "Africa/Tripoli": "طرابلس",
        "Africa/Tunis": "تونس",
        "Africa/Windhoek": "ویندهوک",
        "America/Adak": "ایدک",
        "America/Anchorage": "انکوریج",
        "America/Anguilla": "آنگوئیلا",
        "America/Antigua": "آنتیگوا",
        "America/Araguaina": "آراگواینا",
        "America/Argentina/La_Rioja": "لاریوخا",
        "America/Argentina/Rio_Gallegos": "ریوگالگوس",
        "America/Argentina/Salta": "سالتا",
        "America/Argentina/San_Juan": "سن‌خوان",
        "America/Argentina/San_Luis": "سن‌لوئیس",
        "America/Argentina/Tucuman": "توکومن",
        "America/Argentina/Ushuaia": "اوشوایا",
        "America/Aruba": "اروبا",
        "America/Asuncion": "آسونسیون",
        "America/Bahia": "بایا",
        "America/Bahia_Banderas": "باهیا باندراس",
        "America/Barbados": "باربادوس",
        "America/Belem": "بلم",
        "America/Belize": "بلیز",
        "America/Blanc-Sablon": "بلان‐Subscriptionلون",
        "America/Boa_Vista": "بوئاویستا",
        "America/Bogota": "بوگوتا",
        "America/Boise": "بویسی",
        "America/Buenos_Aires": "بوئنوس‌آیرس",
        "America/Cambridge_Bay": "کمبریج‌بی",
        "America/Campo_Grande": "کمپو گرانده",
        "America/Cancun": "کانکون",
        "America/Caracas": "کاراکاس",
        "America/Catamarca": "کاتامارکا",
        "America/Cayenne": "کاین",
        "America/Cayman": "کیمن",
        "America/Chicago": "شیکاگو",
        "America/Chihuahua": "چیواوا",
        "America/Ciudad_Juarez": "سیوداد خوارز",
        "America/Coral_Harbour": "اتکوکان",
        "America/Cordoba": "کوردووا",
        "America/Costa_Rica": "کاستاریکا",
        "America/Creston": "کرستون",
        "America/Cuiaba": "کویاوا",
        "America/Curacao": "کوراسائو",
        "America/Danmarkshavn": "دانمارکس‌هاون",
        "America/Dawson": "داوسن",
        "America/Dawson_Creek": "داوسن کریک",
        "America/Denver": "دنور",
        "America/Detroit": "دیترویت",
        "America/Dominica": "دومینیکا",
        "America/Edmonton": "ادمونتون",
        "America/Eirunepe": "ایرونپه",
        "America/El_Salvador": "السالوادور",
        "America/Fort_Nelson": "فورت نلسون",
        "America/Fortaleza": "فورتالزا",
        "America/Glace_Bay": "گلیس‌بی",
        "America/Godthab": "نووک",
        "America/Goose_Bay": "گوس‌بی",
        "America/Grand_Turk": "گراند تورک",
        "America/Grenada": "گرنادا",
        "America/Guadeloupe": "گوادلوپ",
        "America/Guatemala": "گواتمالا",
        "America/Guayaquil": "گوایاکیل",
        "America/Guyana": "گویان",
        "America/Halifax": "هلیفکس",
        "America/Havana": "هاوانا",
        "America/Hermosillo": "ارموسیو",
        "America/Indiana/Knox": "ناکس، ایندیانا",
        "America/Indiana/Marengo": "مارنگو، ایندیانا",
        "America/Indiana/Petersburg": "پیترزبرگ، ایندیانا",
        "America/Indiana/Tell_City": "تل‌سیتی، ایندیانا",
        "America/Indiana/Vevay": "ویوی، ایندیانا",
        "America/Indiana/Vincennes": "وینسنس، اندیانا",
        "America/Indiana/Winamac": "ویناماک، ایندیانا",
        "America/Indianapolis": "ایندیاناپولیس",
        "America/Inuvik": "اینوویک",
        "America/Iqaluit": "ایکلوئت",
        "America/Jamaica": "جامائیکا",
        "America/Jujuy": "خوخوی",
        "America/Juneau": "جونو",
        "America/Kentucky/Monticello": "مانتیسلو، کنتاکی",
        "America/Kralendijk": "کرالندیک",
        "America/La_Paz": "لاپاز",
        "America/Lima": "لیما",
        "America/Los_Angeles": "لوس‌آنجلس",
        "America/Louisville": "لوئیزویل",
        "America/Lower_Princes": "بخش شاهزاده‌‌نشین پایین",
        "America/Maceio": "ماسیو",
        "America/Managua": "ماناگوا",
        "America/Manaus": "ماناوس",
        "America/Marigot": "ماریگات",
        "America/Martinique": "مارتینیک",
        "America/Matamoros": "ماتاموروس",
        "America/Mazatlan": "ماساتلان",
        "America/Mendoza": "مندوسا",
        "America/Menominee": "منامینی",
        "America/Merida": "مریدا",
        "America/Metlakatla": "متالاکاتلا",
        "America/Mexico_City": "مکزیکوسیتی",
        "America/Miquelon": "میکلون",
        "America/Moncton": "مانکتون",
        "America/Monterrey": "مونتری",
        "America/Montevideo": "مونته‌ویدئو",
        "America/Montserrat": "مونتسرات",
        "America/Nassau": "ناسائو",
        "America/New_York": "نیویورک",
        "America/Nome": "نوم",
        "America/Noronha": "نورونیا",
        "America/North_Dakota/Beulah": "بیولا، داکوتای شمالی",
        "America/North_Dakota/Center": "سنتر، داکوتای شمالی",
        "America/North_Dakota/New_Salem": "نیوسالم، داکوتای شمالی",
        "America/Ojinaga": "اوجیناگا",
        "America/Panama": "پاناما",
        "America/Paramaribo": "پاراماریبو",
        "America/Phoenix": "فینکس",
        "America/Port-au-Prince": "پورتوپرنس",
        "America/Port_of_Spain": "پورت‌آواسپین",
        "America/Porto_Velho": "پورتوولیو",
        "America/Puerto_Rico": "پورتوریکو",
        "America/Punta_Arenas": "پونتا آرناس",
        "America/Rankin_Inlet": "خلیجک رنکین",
        "America/Recife": "ریسیفی",
        "America/Regina": "رجاینا",
        "America/Resolute": "رزولوت",
        "America/Rio_Branco": "ریوبرانکو",
        "America/Santarem": "سنتارم",
        "America/Santiago": "سانتیاگو",
        "America/Santo_Domingo": "سانتو دومینگو",
        "America/Sao_Paulo": "سائوپائولو",
        "America/Scoresbysund": "اسکورسبیسوند",
        "America/Sitka": "سیتکا",
        "America/St_Barthelemy": "سنت بارتلمی",
        "America/St_Johns": "سنت جان",
        "America/St_Kitts": "سنت کیتس",
        "America/St_Lucia": "سنت لوسیا",
        "America/St_Thomas": "سنت توماس",
        "America/St_Vincent": "سنت وینسنت",
        "America/Swift_Current": "سویفت‌کارنت",
        "America/Tegucigalpa": "تگوسیگالپا",
        "America/Thule": "تول",
        "America/Tijuana": "تیخوانا",
        "America/Toronto": "تورنتو",
        "America/Tortola": "تورتولا",
        "America/Vancouver": "ونکوور",
        "America/Whitehorse": "وایت‌هورس",
        "America/Winnipeg": "وینیپگ",
        "America/Yakutat": "یاکوتات",
        "Antarctica/Casey": "کیسی",
        "Antarctica/Davis": "دیویس",
        "Antarctica/DumontDUrville": "دومون دورویل",
        "Antarctica/Macquarie": "مکواری",
        "Antarctica/Mawson": "ماوسون",
        "Antarctica/McMurdo": "مک‌موردو",
        "Antarctica/Palmer": "پالمر",
        "Antarctica/Rothera": "روترا",
        "Antarctica/Syowa": "شووا",
        "Antarctica/Troll": "ترول",
        "Antarctica/Vostok": "وستوک",
        "Arctic/Longyearbyen": "لانگ‌یربین",
        "Asia/Aden": "عدن",
        "Asia/Almaty": "آلماتی",
        "Asia/Amman": "عَمان",
        "Asia/Anadyr": "آنادیر",
        "Asia/Aqtau": "آقتاو",
        "Asia/Aqtobe": "آقتوبه",
        "Asia/Ashgabat": "عشق‌آباد",
        "Asia/Atyrau": "آتیراو",
        "Asia/Baghdad": "بغداد",
        "Asia/Bahrain": "بحرین",
        "Asia/Baku": "باکو",
        "Asia/Bangkok": "بانکوک",
        "Asia/Barnaul": "بارنائول",
        "Asia/Beirut": "بیروت",
        "Asia/Bishkek": "بیشکک",
        "Asia/Brunei": "برونئی",
        "Asia/Calcutta": "کلکته",
        "Asia/Chita": "چیتا",
        "Asia/Colombo": "کلمبو",
        "Asia/Damascus": "دمشق",
        "Asia/Dhaka": "داکا",
        "Asia/Dili": "دیلی",
        "Asia/Dubai": "دبی",
        "Asia/Dushanbe": "دوشنبه",
        "Asia/Famagusta": "فاماگوستا",
        "Asia/Gaza": "غزه",
        "Asia/Hebron": "الخلیل",
        "Asia/Hong_Kong": "هنگ‌کنگ",
        "Asia/Hovd": "خوود",
        "Asia/Irkutsk": "ایرکوتسک",
        "Asia/Jakarta": "جاکارتا",
        "Asia/Jayapura": "جایاپورا",
        "Asia/Jerusalem": "اورشلیم",
        "Asia/Kabul": "کابل",
        "Asia/Kamchatka": "کامچاتکا",
        "Asia/Karachi": "کراچی",
        "Asia/Katmandu": "کاتماندو",
        "Asia/Khandyga": "خاندیگا",
        "Asia/Krasnoyarsk": "کراسنویارسک",
        "Asia/Kuala_Lumpur": "کوالالامپور",
        "Asia/Kuching": "کوچینگ",
        "Asia/Kuwait": "کویت",
        "Asia/Macau": "ماکائو",
        "Asia/Magadan": "ماگادان",
        "Asia/Makassar": "ماکاسار",
        "Asia/Manila": "مانیل",
        "Asia/Muscat": "مسقط",
        "Asia/Nicosia": "نیکوزیا",
        "Asia/Novokuznetsk": "نوووکوزنتسک",
        "Asia/Novosibirsk": "نووسیبیریسک",
        "Asia/Omsk": "اومسک",
        "Asia/Oral": "اورال",
        "Asia/Phnom_Penh": "پنوم‌پن",
        "Asia/Pontianak": "پونتیاناک",
        "Asia/Pyongyang": "پیونگ‌یانگ",
        "Asia/Qatar": "قطر",
        "Asia/Qostanay": "قوستانای",
        "Asia/Qyzylorda": "قیزیل‌اوردا",
        "Asia/Rangoon": "یانگون",
        "Asia/Riyadh": "ریاض",
        "Asia/Saigon": "هوشی‌مین‌سیتی",
        "Asia/Sakhalin": "ساخالین",
        "Asia/Samarkand": "سمرقند",
        "Asia/Seoul": "سئول",
        "Asia/Shanghai": "شانگهای",
        "Asia/Singapore": "سنگاپور",
        "Asia/Srednekolymsk": "اسردنکولیمسک",
        "Asia/Taipei": "تایپه",
        "Asia/Tashkent": "تاشکند",
        "Asia/Tbilisi": "تفلیس",
        "Asia/Tehran": "تهران",
        "Asia/Thimphu": "تیمفو",
        "Asia/Tokyo": "توکیو",
        "Asia/Tomsk": "تومسک",
        "Asia/Ulaanbaatar": "اولان‌باتور",
        "Asia/Urumqi": "ارومچی",
        "Asia/Ust-Nera": "اوست نرا",
        "Asia/Vientiane": "وینتیان",
        "Asia/Vladivostok": "ولادی‌وستوک",
        "Asia/Yakutsk": "یاکوتسک",
        "Asia/Yekaterinburg": "یکاترینبرگ",
        "Asia/Yerevan": "ایروان",
        "Atlantic/Azores": "آزور",
        "Atlantic/Bermuda": "برمودا",
        "Atlantic/Canary": "قناری",
        "Atlantic/Cape_Verde": "کیپ‌ورد",
        "Atlantic/Faeroe": "فارو",
        "Atlantic/Madeira": "مادیرا",
        "Atlantic/Reykjavik": "ریکیاویک",
        "Atlantic/South_Georgia": "جورجیای جنوبی",
        "Atlantic/St_Helena": "سنت هلنا",
        "Atlantic/Stanley": "استانلی",
        "Australia/Adelaide": "آدلاید",
        "Australia/Brisbane": "بریسبین",
        "Australia/Broken_Hill": "بروکن‌هیل",
        "Australia/Darwin": "داروین",
        "Australia/Eucla": "اوکلا",
        "Australia/Hobart": "هوبارت",
        "Australia/Lindeman": "لیندمن",
        "Australia/Lord_Howe": "لردهاو",
        "Australia/Melbourne": "ملبورن",
        "Australia/Perth": "پرت",
        "Australia/Sydney": "سیدنی",
        "Etc/Unknown": "شهر نامشخص",
        "Europe/Amsterdam": "آمستردام",
        "Europe/Andorra": "آندورا",
        "Europe/Astrakhan": "آستراخان",
        "Europe/Athens": "آتن",
        "Europe/Belgrade": "بلگراد",
        "Europe/Berlin": "برلین",
        "Europe/Bratislava": "براتیسلاوا",
        "Europe/Brussels": "بروکسل",
        "Europe/Bucharest": "بخارست",
        "Europe/Budapest": "بوداپست",
        "Europe/Busingen": "بازنگن",
        "Europe/Chisinau": "کیشیناو",
        "Europe/Copenhagen": "کپنهاگ",
        "Europe/Dublin": "دوبلین",
        "Europe/Gibraltar": "جبل‌الطارق",
        "Europe/Guernsey": "گرنزی",
        "Europe/Helsinki": "هلسینکی",
        "Europe/Isle_of_Man": "جزیرهٔ من",
        "Europe/Istanbul": "استانبول",
        "Europe/Jersey": "جرزی",
        "Europe/Kaliningrad": "کالینینگراد",
        "Europe/Kiev": "کیف",
        "Europe/Kirov": "کیروف",
        "Europe/Lisbon": "لیسبون",
        "Europe/Ljubljana": "لیوبلیانا",
        "Europe/London": "لندن",
        "Europe/Luxembourg": "لوکزامبورگ",
        "Europe/Madrid": "مادرید",
        "Europe/Malta": "مالت",
        "Europe/Mariehamn": "ماریه‌هامن",
        "Europe/Minsk": "مینسک",
        "Europe/Monaco": "موناکو",
        "Europe/Moscow": "مسکو",
        "Europe/Oslo": "اسلو",
        "Europe/Paris": "پاریس",
        "Europe/Podgorica": "پادگاریتسا",
        "Europe/Prague": "پراگ",
        "Europe/Riga": "ریگا",
        "Europe/Rome": "رم",
        "Europe/Samara": "سامارا",
        "Europe/San_Marino": "سان‌مارینو",
        "Europe/Sarajevo": "سارایوو",
        "Europe/Saratov": "ساراتوف",
        "Europe/Simferopol": "سیمفروپل",
        "Europe/Skopje": "اسکوپیه",
        "Europe/Sofia": "صوفیه",
        "Europe/Stockholm": "استکهلم",
        "Europe/Tallinn": "تالین",
        "Europe/Tirane": "تیرانا",
        "Europe/Ulyanovsk": "اولیانوفسک",
        "Europe/Vaduz": "فادوتس",
        "Europe/Vatican": "واتیکان",
        "Europe/Vienna": "وین",
        "Europe/Vilnius": "ویلنیوس",
        "Europe/Volgograd": "ولگاگراد",
        "Europe/Warsaw": "ورشو",
        "Europe/Zagreb": "زاگرب",
        "Europe/Zurich": "زوریخ",
        "Indian/Antananarivo": "آنتاناناریوو",
        "Indian/Chagos": "شاگوس",
        "Indian/Christmas": "کریسمس",
        "Indian/Cocos": "کوکوس",
        "Indian/Comoro": "کومورو",
        "Indian/Kerguelen": "کرگولن",
        "Indian/Mahe": "ماهه",
        "Indian/Maldives": "مالدیو",
        "Indian/Mauritius": "موریس",
        "Indian/Mayotte": "مایوت",
        "Indian/Reunion": "رئونیون",
        "Pacific/Apia": "آپیا",
        "Pacific/Auckland": "اوکلند",
        "Pacific/Bougainville": "بوگنویل",
        "Pacific/Chatham": "چت‌هام",
        "Pacific/Easter": "ایستر",
        "Pacific/Efate": "افاته",
        "Pacific/Enderbury": "اندربری",
        "Pacific/Fakaofo": "فاکائوفو",
        "Pacific/Fiji": "فیجی",
        "Pacific/Funafuti": "فونافوتی",
        "Pacific/Galapagos": "گالاپاگوس",
        "Pacific/Gambier": "گامبیر",
        "Pacific/Guadalcanal": "گوادال‌کانال",
        "Pacific/Guam": "گوام",
        "Pacific/Honolulu": "هونولولو",
        "Pacific/Kanton": "کانتون",
        "Pacific/Kiritimati": "کریتیماتی",
        "Pacific/Kosrae": "کوسرای",
        "Pacific/Kwajalein": "کواجیلین",
        "Pacific/Majuro": "ماجورو",
        "Pacific/Marquesas": "مارکوزه",
        "Pacific/Midway": "میدوی",
        "Pacific/Nauru": "نائورو",
        "Pacific/Niue": "نیوئه",
        "Pacific/Norfolk": "نورفولک",
        "Pacific/Noumea": "نومئا",
        "Pacific/Pago_Pago": "پاگوپاگو",
        "Pacific/Palau": "پالائو",
        "Pacific/Pitcairn": "پیت‌کرن",
        "Pacific/Ponape": "پانپی",
        "Pacific/Port_Moresby": "پورت‌مورزبی",
        "Pacific/Rarotonga": "راروتونگا",
        "Pacific/Saipan": "سایپان",
        "Pacific/Tahiti": "تاهیتی",
        "Pacific/Tarawa": "تاراوا",
        "Pacific/Tongatapu": "تونگاتاپو",
        "Pacific/Truk": "چوک",
        "Pacific/Wake": "ویک",
        "Pacific/Wallis": "والیس"
      };
      const FA_CITY_ALIASES = {
        "Abidjan": "آبیجان",
        "Accra": "اکرا",
        "Adak": "ایدک",
        "Addis Ababa": "آدیس آبابا",
        "Adelaide": "آدلاید",
        "Aden": "عدن",
        "Algiers": "الجزیره",
        "Almaty": "آلماتی",
        "Amman": "عَمان",
        "Amsterdam": "آمستردام",
        "Anadyr": "آنادیر",
        "Anchorage": "انکوریج",
        "Andorra": "آندورا",
        "Anguilla": "آنگوئیلا",
        "Antananarivo": "آنتاناناریوو",
        "Antigua": "آنتیگوا",
        "Apia": "آپیا",
        "Aqtau": "آقتاو",
        "Aqtobe": "آقتوبه",
        "Araguaina": "آراگواینا",
        "Aruba": "اروبا",
        "Ashgabat": "عشق‌آباد",
        "Asmara": "اسمره",
        "Astrakhan": "آستراخان",
        "Asunción": "آسونسیون",
        "Athens": "آتن",
        "Atikokan": "اتکوکان",
        "Atyrau": "آتیراو",
        "Auckland": "اوکلند",
        "Azores": "آزور",
        "Baghdad": "بغداد",
        "Bahia": "بایا",
        "Bahrain": "بحرین",
        "Bahía de Banderas": "باهیا باندراس",
        "Baku": "باکو",
        "Bamako": "باماکو",
        "Bangkok": "بانکوک",
        "Bangui": "بانگی",
        "Banjul": "بانجول",
        "Barbados": "باربادوس",
        "Barnaul": "بارنائول",
        "Beirut": "بیروت",
        "Belem": "بلم",
        "Belgrade": "بلگراد",
        "Belize": "بلیز",
        "Berlin": "برلین",
        "Bermuda": "برمودا",
        "Beulah, North Dakota": "بیولا، داکوتای شمالی",
        "Bishkek": "بیشکک",
        "Bissau": "بیسائو",
        "Blanc-Sablon": "بلان‐Subscriptionلون",
        "Blantyre": "بلانتیره",
        "Boa Vista": "بوئاویستا",
        "Bogota": "بوگوتا",
        "Boise": "بویسی",
        "Bougainville": "بوگنویل",
        "Bratislava": "براتیسلاوا",
        "Brazzaville": "برازویل",
        "Brisbane": "بریسبین",
        "Broken Hill": "بروکن‌هیل",
        "Brunei": "برونئی",
        "Brussels": "بروکسل",
        "Bucharest": "بخارست",
        "Budapest": "بوداپست",
        "Buenos Aires": "بوئنوس‌آیرس",
        "Bujumbura": "بوجومبورا",
        "Busingen": "بازنگن",
        "Cairo": "قاهره",
        "Cambridge Bay": "کمبریج‌بی",
        "Campo Grande": "کمپو گرانده",
        "Canary": "قناری",
        "Cancún": "کانکون",
        "Cape Verde": "کیپ‌ورد",
        "Caracas": "کاراکاس",
        "Casablanca": "کازابلانکا",
        "Casey": "کیسی",
        "Catamarca": "کاتامارکا",
        "Cayenne": "کاین",
        "Cayman": "کیمن",
        "Center, North Dakota": "سنتر، داکوتای شمالی",
        "Ceuta": "سبته",
        "Chagos": "شاگوس",
        "Chatham": "چت‌هام",
        "Chicago": "شیکاگو",
        "Chihuahua": "چیواوا",
        "Chisinau": "کیشیناو",
        "Chita": "چیتا",
        "Christmas Island": "کریسمس",
        "Chuuk": "چوک",
        "Ciudad Juárez": "سیوداد خوارز",
        "Cocos Islands": "کوکوس",
        "Colombo": "کلمبو",
        "Comoro": "کومورو",
        "Conakry": "کوناکری",
        "Copenhagen": "کپنهاگ",
        "Cordoba": "کوردووا",
        "Costa Rica": "کاستاریکا",
        "Creston": "کرستون",
        "Cuiaba": "کویاوا",
        "Curaçao": "کوراسائو",
        "Dakar": "داکار",
        "Damascus": "دمشق",
        "Danmarkshavn": "دانمارکس‌هاون",
        "Dar es Salaam": "دارالسلام",
        "Darwin": "داروین",
        "Davis": "دیویس",
        "Dawson": "داوسن",
        "Dawson Creek": "داوسن کریک",
        "Denver": "دنور",
        "Detroit": "دیترویت",
        "Dhaka": "داکا",
        "Dili": "دیلی",
        "Djibouti": "جیبوتی",
        "Dominica": "دومینیکا",
        "Douala": "دوآلا",
        "Dubai": "دبی",
        "Dumont-d’Urville": "دومون دورویل",
        "Dushanbe": "دوشنبه",
        "Easter Island": "ایستر",
        "Edmonton": "ادمونتون",
        "Efate": "افاته",
        "Eirunepe": "ایرونپه",
        "El Aaiun": "العیون",
        "El Salvador": "السالوادور",
        "Enderbury": "اندربری",
        "Eucla": "اوکلا",
        "Fakaofo": "فاکائوفو",
        "Famagusta": "فاماگوستا",
        "Faroe": "فارو",
        "Fernando de Noronha": "نورونیا",
        "Fiji": "فیجی",
        "Fort Nelson": "فورت نلسون",
        "Fortaleza": "فورتالزا",
        "Freetown": "فری‌تاون",
        "Funafuti": "فونافوتی",
        "Gaborone": "گابورون",
        "Galapagos": "گالاپاگوس",
        "Gambier": "گامبیر",
        "Gaza": "غزه",
        "Gibraltar": "جبل‌الطارق",
        "Glace Bay": "گلیس‌بی",
        "Goose Bay": "گوس‌بی",
        "Grand Turk": "گراند تورک",
        "Grenada": "گرنادا",
        "Guadalcanal": "گوادال‌کانال",
        "Guadeloupe": "گوادلوپ",
        "Guam": "گوام",
        "Guatemala": "گواتمالا",
        "Guayaquil": "گوایاکیل",
        "Guernsey": "گرنزی",
        "Guyana": "گویان",
        "Halifax": "هلیفکس",
        "Harare": "هراره",
        "Havana": "هاوانا",
        "Hebron": "الخلیل",
        "Helsinki": "هلسینکی",
        "Hermosillo": "ارموسیو",
        "Ho Chi Minh City": "هوشی‌مین‌سیتی",
        "Hobart": "هوبارت",
        "Hong Kong": "هنگ‌کنگ",
        "Hovd": "خوود",
        "Indianapolis": "ایندیاناپولیس",
        "Inuvik": "اینوویک",
        "Iqaluit": "ایکلوئت",
        "Irkutsk": "ایرکوتسک",
        "Isle of Man": "جزیرهٔ من",
        "Istanbul": "استانبول",
        "Ittoqqortoormiit": "اسکورسبیسوند",
        "Jakarta": "جاکارتا",
        "Jamaica": "جامائیکا",
        "Jayapura": "جایاپورا",
        "Jersey": "جرزی",
        "Jerusalem": "اورشلیم",
        "Johannesburg": "ژوهانسبورگ",
        "Juba": "جوبا",
        "Jujuy": "خوخوی",
        "Juneau": "جونو",
        "Kabul": "کابل",
        "Kaliningrad": "کالینینگراد",
        "Kamchatka": "کامچاتکا",
        "Kampala": "کامپالا",
        "Kanton": "کانتون",
        "Karachi": "کراچی",
        "Kathmandu": "کاتماندو",
        "Kerguelen": "کرگولن",
        "Khandyga": "خاندیگا",
        "Khartoum": "خارطوم",
        "Kigali": "کیگالی",
        "Kinshasa": "کینشاسا",
        "Kiritimati": "کریتیماتی",
        "Kirov": "کیروف",
        "Knox, Indiana": "ناکس، ایندیانا",
        "Kolkata": "کلکته",
        "Kosrae": "کوسرای",
        "Kostanay": "قوستانای",
        "Kralendijk": "کرالندیک",
        "Krasnoyarsk": "کراسنویارسک",
        "Kuala Lumpur": "کوالالامپور",
        "Kuching": "کوچینگ",
        "Kuwait": "کویت",
        "Kwajalein": "کواجیلین",
        "Kyiv": "کیف",
        "La Paz": "لاپاز",
        "La Rioja": "لاریوخا",
        "Lagos": "لاگوس",
        "Libreville": "لیبرویل",
        "Lima": "لیما",
        "Lindeman": "لیندمن",
        "Lisbon": "لیسبون",
        "Ljubljana": "لیوبلیانا",
        "Lome": "لومه",
        "Longyearbyen": "لانگ‌یربین",
        "Lord Howe Island": "لردهاو",
        "Los Angeles": "لوس‌آنجلس",
        "Louisville": "لوئیزویل",
        "Lower Prince’s Quarter": "بخش شاهزاده‌‌نشین پایین",
        "Luanda": "لواندا",
        "Lubumbashi": "لوبومباشی",
        "Lusaka": "لوزاکا",
        "Luxembourg": "لوکزامبورگ",
        "Macao": "ماکائو",
        "Maceio": "ماسیو",
        "Macquarie Island": "مکواری",
        "Madeira": "مادیرا",
        "Madrid": "مادرید",
        "Magadan": "ماگادان",
        "Mahe": "ماهه",
        "Majuro": "ماجورو",
        "Makassar": "ماکاسار",
        "Malabo": "مالابو",
        "Maldives": "مالدیو",
        "Malta": "مالت",
        "Managua": "ماناگوا",
        "Manaus": "ماناوس",
        "Manila": "مانیل",
        "Maputo": "ماپوتو",
        "Marengo, Indiana": "مارنگو، ایندیانا",
        "Mariehamn": "ماریه‌هامن",
        "Marigot": "ماریگات",
        "Marquesas": "مارکوزه",
        "Martinique": "مارتینیک",
        "Maseru": "ماسرو",
        "Matamoros": "ماتاموروس",
        "Mauritius": "موریس",
        "Mawson": "ماوسون",
        "Mayotte": "مایوت",
        "Mazatlan": "ماساتلان",
        "Mbabane": "مبابانه",
        "McMurdo": "مک‌موردو",
        "Melbourne": "ملبورن",
        "Mendoza": "مندوسا",
        "Menominee": "منامینی",
        "Metlakatla": "متالاکاتلا",
        "Mexico City": "مکزیکوسیتی",
        "Midway": "میدوی",
        "Minsk": "مینسک",
        "Miquelon": "میکلون",
        "Mogadishu": "موگادیشو",
        "Monaco": "موناکو",
        "Moncton": "مانکتون",
        "Monrovia": "مونروویا",
        "Monterrey": "مونتری",
        "Montevideo": "مونته‌ویدئو",
        "Monticello, Kentucky": "مانتیسلو، کنتاکی",
        "Montserrat": "مونتسرات",
        "Moscow": "مسکو",
        "Muscat": "مسقط",
        "Mérida": "مریدا",
        "Nairobi": "نایروبی",
        "Nassau": "ناسائو",
        "Nauru": "نائورو",
        "Ndjamena": "انجامنا",
        "New Salem, North Dakota": "نیوسالم، داکوتای شمالی",
        "New York": "نیویورک",
        "Niamey": "نیامی",
        "Nicosia": "نیکوزیا",
        "Niue": "نیوئه",
        "Nome": "نوم",
        "Norfolk Island": "نورفولک",
        "Nouakchott": "نوآکشوت",
        "Noumea": "نومئا",
        "Novokuznetsk": "نوووکوزنتسک",
        "Novosibirsk": "نووسیبیریسک",
        "Nuuk": "نووک",
        "Ojinaga": "اوجیناگا",
        "Omsk": "اومسک",
        "Oral": "اورال",
        "Oslo": "اسلو",
        "Ouagadougou": "اوآگادوگو",
        "Pago Pago": "پاگوپاگو",
        "Palau": "پالائو",
        "Palmer": "پالمر",
        "Panama": "پاناما",
        "Paramaribo": "پاراماریبو",
        "Paris": "پاریس",
        "Perth": "پرت",
        "Petersburg, Indiana": "پیترزبرگ، ایندیانا",
        "Phnom Penh": "پنوم‌پن",
        "Phoenix": "فینکس",
        "Pitcairn": "پیت‌کرن",
        "Podgorica": "پادگاریتسا",
        "Pohnpei": "پانپی",
        "Pontianak": "پونتیاناک",
        "Port Moresby": "پورت‌مورزبی",
        "Port of Spain": "پورت‌آواسپین",
        "Port-au-Prince": "پورتوپرنس",
        "Porto Velho": "پورتوولیو",
        "Porto-Novo": "پورتو نووو",
        "Prague": "پراگ",
        "Puerto Rico": "پورتوریکو",
        "Punta Arenas": "پونتا آرناس",
        "Pyongyang": "پیونگ‌یانگ",
        "Qatar": "قطر",
        "Qyzylorda": "قیزیل‌اوردا",
        "Rankin Inlet": "خلیجک رنکین",
        "Rarotonga": "راروتونگا",
        "Recife": "ریسیفی",
        "Regina": "رجاینا",
        "Resolute": "رزولوت",
        "Reykjavik": "ریکیاویک",
        "Riga": "ریگا",
        "Rio Branco": "ریوبرانکو",
        "Rio Gallegos": "ریوگالگوس",
        "Riyadh": "ریاض",
        "Rome": "رم",
        "Rothera": "روترا",
        "Réunion": "رئونیون",
        "Saipan": "سایپان",
        "Sakhalin": "ساخالین",
        "Salta": "سالتا",
        "Samara": "سامارا",
        "Samarkand": "سمرقند",
        "San Juan": "سن‌خوان",
        "San Luis": "سن‌لوئیس",
        "San Marino": "سان‌مارینو",
        "Santarem": "سنتارم",
        "Santiago": "سانتیاگو",
        "Santo Domingo": "سانتو دومینگو",
        "Sao Paulo": "سائوپائولو",
        "Sarajevo": "سارایوو",
        "Saratov": "ساراتوف",
        "Seoul": "سئول",
        "Shanghai": "شانگهای",
        "Simferopol": "سیمفروپل",
        "Singapore": "سنگاپور",
        "Sitka": "سیتکا",
        "Skopje": "اسکوپیه",
        "Sofia": "صوفیه",
        "South Georgia": "جورجیای جنوبی",
        "Srednekolymsk": "اسردنکولیمسک",
        "St. Barthélemy": "سنت بارتلمی",
        "St. Helena": "سنت هلنا",
        "St. John’s": "سنت جان",
        "St. Kitts": "سنت کیتس",
        "St. Lucia": "سنت لوسیا",
        "St. Thomas": "سنت توماس",
        "St. Vincent": "سنت وینسنت",
        "Stanley": "استانلی",
        "Stockholm": "استکهلم",
        "Swift Current": "سویفت‌کارنت",
        "Sydney": "سیدنی",
        "Syowa": "شووا",
        "São Tomé": "سائوتومه",
        "Tahiti": "تاهیتی",
        "Taipei": "تایپه",
        "Tallinn": "تالین",
        "Tarawa": "تاراوا",
        "Tashkent": "تاشکند",
        "Tbilisi": "تفلیس",
        "Tegucigalpa": "تگوسیگالپا",
        "Tehran": "تهران",
        "Tell City, Indiana": "تل‌سیتی، ایندیانا",
        "Thimphu": "تیمفو",
        "Thule": "تول",
        "Tijuana": "تیخوانا",
        "Tirane": "تیرانا",
        "Tokyo": "توکیو",
        "Tomsk": "تومسک",
        "Tongatapu": "تونگاتاپو",
        "Toronto": "تورنتو",
        "Tortola": "تورتولا",
        "Tripoli": "طرابلس",
        "Troll": "ترول",
        "Tucuman": "توکومن",
        "Tunis": "تونس",
        "Ulaanbaatar": "اولان‌باتور",
        "Ulyanovsk": "اولیانوفسک",
        "Unknown City": "شهر نامشخص",
        "Urumqi": "ارومچی",
        "Ushuaia": "اوشوایا",
        "Ust-Nera": "اوست نرا",
        "Vaduz": "فادوتس",
        "Vancouver": "ونکوور",
        "Vatican": "واتیکان",
        "Vevay, Indiana": "ویوی، ایندیانا",
        "Vienna": "وین",
        "Vientiane": "وینتیان",
        "Vilnius": "ویلنیوس",
        "Vincennes, Indiana": "وینسنس، اندیانا",
        "Vladivostok": "ولادی‌وستوک",
        "Volgograd": "ولگاگراد",
        "Vostok": "وستوک",
        "Wake Island": "ویک",
        "Wallis": "والیس",
        "Warsaw": "ورشو",
        "Whitehorse": "وایت‌هورس",
        "Winamac, Indiana": "ویناماک، ایندیانا",
        "Windhoek": "ویندهوک",
        "Winnipeg": "وینیپگ",
        "Yakutat": "یاکوتات",
        "Yakutsk": "یاکوتسک",
        "Yangon": "یانگون",
        "Yekaterinburg": "یکاترینبرگ",
        "Yerevan": "ایروان",
        "Zagreb": "زاگرب",
        "Zurich": "زوریخ"
      };
      const FA_REGIONS = {
        'North Holland': 'هلند شمالی',
        'South Holland': 'هلند جنوبی',
        'Flevoland': 'فلِوولاند',
        'Utrecht': 'اوترخت',
        'Gelderland': 'خلدرلاند',
        'Overijssel': 'اوِریسل',
        'Zeeland': 'زیلاند',
        'Groningen': 'خرونینگن',
        'Friesland': 'فریسلاند',
        'Limburg': 'لیمبورخ',
        'Drenthe': 'درنته',
        'Bavaria': 'بایرن',
        'Berlin': 'برلین',
        'Hamburg': 'هامبورگ',
        'Hesse': 'هسن',
        'North Rhine-Westphalia': 'نوردراین-وستفالن',
        'California': 'کالیفرنیا',
        'New York': 'نیویورک',
        'Texas': 'تگزاس',
        'Florida': 'فلوریدا',
        'Washington': 'واشینگتن',
        'Ontario': 'انتاریو',
        'Quebec': 'کبک',
        'British Columbia': 'بریتیش کلمبیا',
        'Île-de-France': 'ایل-دو-فرانس',
        'England': 'انگلستان',
        'Scotland': 'اسکاتلند',
        'Wales': 'ولز',
        'Northern Ireland': 'ایرلند شمالی'
      };
      const trGeo = (type, value) => {
        const raw = String(value || '').trim();
        if(!raw) return '';
        if(isEn) return raw;
        if(type === 'country') {
          const code = String(d.country_code || '').trim().toUpperCase();
          return FA_COUNTRIES[code] || d.country_fa || raw;
        }
        if(type === 'timezone') {
          return FA_TZ_CITIES[raw] ? String(raw).split('/')[0] + '/' + FA_TZ_CITIES[raw] : raw;
        }
        if(type === 'city') {
          return FA_CITY_ALIASES[raw] || raw;
        }
        if(type === 'region') {
          return FA_REGIONS[raw] || raw;
        }
        return raw;
      };

      const country = esc(trGeo('country', d.country || d.country_fa || '—'));
      let cityValue = trGeo('city', d.city);
      if(!isEn && d.timezone && FA_TZ_CITIES[d.timezone]) {
        const tzCity = FA_TZ_CITIES[d.timezone];
        const rawCity = String(d.city || '').trim();
        const enTzCity = FA_CITY_ALIASES[rawCity];
        // اگر شهر با نام شهرِ timezone هم‌خوانی داشت، Version‌ی محلی‌شده‌ی CLDR را ترجیح بده.
        if(enTzCity || !rawCity) cityValue = tzCity;
      }
      const city = esc(cityValue);
      const region = (d.region && d.region !== d.city) ? esc(trGeo('region', d.region)) : '';
      const isp = esc(d.isp || d.org || '');
      const org = d.org && d.org !== d.isp ? esc(d.org) : '';
      const asn = d.asn ? esc(d.asn) : '';
      const timezone = d.timezone ? esc(trGeo('timezone', d.timezone)) : '';
      const parts = [country, city, region, isp, org, asn, timezone].filter(Boolean);
      const meta = parts.map((part, i) =>
        `${i ? '<span class="srv-info-sep">·</span>' : ''}<span class="srv-info-part" dir="auto">${part}</span>`
      ).join('');
      full.innerHTML = `
        <div class="srv-info-main">
          <span class="srv-info-flag-wrap"><img id="srv-info-flag" class="srv-info-flag" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer"></span>
          <div class="srv-info-copy">
            <div class="srv-info-ip" dir="ltr">${ip}</div>
            <div class="srv-info-meta">${meta}</div>
          </div>
        </div>`;
      setServerFlag('srv-info-flag', d.country_code, d.flag || '🌐');
    }
  }catch(e){ console.warn('server-info failed: ', e); }
}
document.addEventListener('DOMContentLoaded',async()=>{
  applyTheme(isDark);
  applyUiLang();
  await checkAuth();
  await loadServerInfo();
  initCharts();
  document.getElementById('set-host').textContent=location.host;
  fetchStats();fetchSys();fetchDefaultClientLink();loadLinks();loadInbounds();syncFx();
  tgLoad();
  setInterval(fetchStats,4000);
  setInterval(()=>{if(!document.hidden&&document.getElementById('pg-overview').classList.contains('on'))fetchSys();},4000);
  setInterval(()=>{
    if(document.getElementById('pg-users').classList.contains('on'))loadLinks();
    
    
    if(document.getElementById('pg-connections').classList.contains('on'))loadConns();
    if(document.getElementById('pg-logs').classList.contains('on')){loadActivity();loadErrs();}
  },5000);
});
/* ═══════════════════════════════════════════════════════════════════════
   LOG MESSAGE TRANSLATOR
   ─────────────────────────────────────────────────────────────────────
   پیام‌های لاگ از سرور به فارسی میان و ZWNJ دارن.
   الگوها ابتدا به string نوشته می‌شن، بعد ZWNJ و کاراکترهای کنترلی از
   خودشون و از input پاک می‌شه و در نهایت به RegExp تبدیل می‌شن.
   ═══════════════════════════════════════════════════════════════════════ */

/* پاک‌سازی ZWNJ + کاراکترهای کنترلی RTL/LTR + فاصله‌های اضافی */
function cleanLogText(s){
  return String(s || '')
    .replace(/[\u200b\u200c\u200d\u200e\u200f\u202a-\u202e]/g, '')
    .trim();
}

/* الگوها — به‌صورت string، بدون توجه به ZWNJ (چون خودمان پاک می‌کنیم) */
const LOG_PATTERNS_RAW = [
  /* ── Auth ── */
  ['^ورود موفق به پنل از (.+)$',                     'Successfully signed in from $1'],
  ['^تلاش ورود ناموفق از (.+)$',                     'Failed login attempt from $1'],
  ['^اطلاعات ورود پنل تغییر کرد: (.+)$',             'Panel credentials changed: $1'],
  ['^رمز عبور پنل تغییر کرد$',                        'Panel password changed'],

  /* ── Connection ── */
  ['^اتصال جدید از (.+?) \\(کانفیگ (.+)\\)$',                'New connection from $1 (config $2)'],
  ['^اتصال (.+?) به کانفیگ «(.+)» رد شد \\(محدودیت تعداد آی‌پی\\)$', 'Connection from $1 to config "$2" rejected (IP limit reached)'],

  /* ── Config (link) ── */
  ['^کانفیگ «(.+?)» ساخته شد$',                       'Configuration "$1" created'],
  ['^کانفیگ «(.+?)» حذف شد$',                         'Configuration "$1" deleted'],
  ['^کانفیگ «(.+?)» فعال شد$',                        'Configuration "$1" enabled'],
  ['^کانفیگ «(.+?)» غیرفعال شد$',                     'Configuration "$1" disabled'],
  ['^کانفیگ «(.+?)» ویرایش شد: (.+)$',               'Configuration "$1" edited: $2'],
  ['^کانفیگ «(.+?)» ویرایش شد$',                      'Configuration "$1" edited'],
  ['^مصرف کانفیگ «(.+?)» ریست شد$',                   'Configuration "$1" usage reset'],
  ['^کانفیگ «(.+?)» به گروه اضافه شد$',              'Configuration "$1" added to group'],
  ['^کانفیگ «(.+?)» از گروه خارج شد$',               'Configuration "$1" removed from group'],
  ['^Sub Token کانفیگ «(.+?)» تنظیم شد: (.+)$',      'Configuration "$1" Sub Token set: $2'],

  /* ── Subscription Group ── */
  ['^گروه «(.+?)» ساخته شد$',                         'Group "$1" created'],
  ['^گروه «(.+?)» حذف شد$',                           'Group "$1" deleted'],

  /* ── System ── */
  ['^سرور راه‌اندازی شد$',                             'Server started'],
  ['^ربات تلگرام فعال شد \\(@(.+)\\)$',               'Telegram bot enabled (@$1)'],
  ['^ربات تلگرام غیرفعال شد \\(@(.+)\\)$',            'Telegram bot disabled (@$1)'],
  ['^ربات تلگرام فعال شد$',                            'Telegram bot enabled'],
  ['^ربات تلگرام غیرفعال شد$',                         'Telegram bot disabled'],
  ['^ربات تلگرام متوقف شد$',                            'Telegram bot stopped'],
];

/* تبدیل به RegExp با پاک‌سازی خود الگو */
const LOG_PATTERNS = LOG_PATTERNS_RAW.map(function(pair){
  const pattern = cleanLogText(pair[0]);
  const replacement = pair[1];
  return [new RegExp(pattern), replacement];
});

function translateLogMessage(msg, lang){
  if(!msg) return msg;
  const cleaned = cleanLogText(msg);
  if(lang !== 'en') return cleaned;
  for(let i = 0; i < LOG_PATTERNS.length; i++){
    const re = LOG_PATTERNS[i][0];
    const rep = LOG_PATTERNS[i][1];
    if(re.test(cleaned)) return cleaned.replace(re, rep);
  }
  return cleaned;
}
</script>
</body></html>"""


# جایگزینی نهایی لوگو در صفحات استاتیک (LOGIN_HTML / DASHBOARD_HTML)
LOGIN_HTML = (
    LOGIN_HTML
    .replace("__THEME_CSS__", _THEME_CSS)
    .replace("__LOGIN_CSS__", _LOGIN_CSS)
    .replace("__LOGO_B64__", LOGO_B64)
    .replace("__LANG_CENTER__", LANG_CENTER_JS)
)
DASHBOARD_HTML = (
    DASHBOARD_HTML
    .replace("__THEME_CSS__", _THEME_CSS)
    .replace("__DASHBOARD_CSS__", _DASHBOARD_CSS)
    .replace("__LOGO_B64__", LOGO_B64)
    .replace("__LANG_CENTER__", LANG_CENTER_JS)
)

# OMID // NEON ARENA — gaming visual layer (set OMID_SKIN=off to disable)
from gaming_skin import inject_gaming_skin
LOGIN_HTML = inject_gaming_skin(LOGIN_HTML, "login")
DASHBOARD_HTML = inject_gaming_skin(DASHBOARD_HTML, "dash")
