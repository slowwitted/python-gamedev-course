# راهنمای گام‌به‌گام و تشریح کد بازی ۵: تتریس (Tetris)

## هدف آموزشی این فصل
تتریس یکی از بهترین تمرین‌ها برای تسلط کامل بر **ماتریس‌های ۲بعدی**، **تبدیل‌های خطی (چرخش)** و **منطق برخورد شبکه‌ای** است:
1. نمایش صفحه `10×20` با ماتریس رنگ‌ها (`None` یا تاپل `(R, G, B)`).
2. چرخش ۹۰ درجه ساعت‌گرد ماتریس با ترفند یک‌خطی پایتون (`zip(*matrix[::-1])`).
3. الگوریتم **7-Bag Randomizer** (استاندارد تتریس مدرن) برای توزیع منصفانه قطعات.
4. پیاده‌سازی **Wall-Kick**، **Ghost Piece (سایه محل فرود)**، **Hard Drop** و حذف ردیف‌های کامل.

## نحوه اجرا
```bash
python 05_tetris/main.py
```
- حرکت چپ/راست: `A/D` یا جهت‌نماهای چپ/راست | چرخش: `W` یا بالا
- سقوط سریع (Soft Drop): `S` یا پایین | سقوط آنی (Hard Drop): `Space`
- توقف: `P` | شروع مجدد: `R`

---

## معماری فایل `main.py`

| کلاس | مسئولیت | متدهای کلیدی |
| :--- | :--- | :--- |
| **`Piece`** | قطعه در حال سقوط (نام، ماتریس، رنگ، مختصات `x, y`) | `rotated_cw()` |
| **`TetrisGame`** | ماتریس صفحه، کیسه 7-Bag، برخورد، قفل کردن قطعه و امتیاز | `is_valid_position()`, `rotate()`, `get_ghost_y()`, `hard_drop()`, `_clear_full_lines()` |
| **`TetrisApp`** | رسم تخته، سایه قطعه، پنل قطعه بعدی و تایمر جاذبه | `run()`, `_draw_block()`, `_draw()` |

---

## آموزش گام‌به‌گام و تشریح دستورات کلیدی کد

### گام ۱: چرخش ۹۰ درجه ماتریس در یک خط پایتونی
در کلاس `Piece` می‌بینید:
```python
def rotated_cw(self) -> list[list[int]]:
    return [list(row) for row in zip(*self.matrix[::-1])]
```
این دستور دقیقاً چه می‌کند؟ فرض کنید قطعه `T` را داریم:
1. `self.matrix` = `[[0, 1, 0], [1, 1, 1]]`
2. `self.matrix[::-1]` سطرها را برعکس می‌کند ← `[[1, 1, 1], [0, 1, 0]]`
3. عملگر `*` (Unpacking) سطرها را به عنوان آرگومان‌های جدا به `zip()` می‌دهد و `zip` ستون‌های متناظر را جفت می‌کند (ترانهاده / Transpose) ← `[(1, 0), (1, 1), (1, 0)]`
4. تبدیل هر تاپل به `list` ماتریس چرخیده ۹۰ درجه ساعت‌گرد را برمی‌گرداند!

### گام ۲: الگوریتم 7-Bag Randomizer
اگر هر بار با `random.choice` قطعه انتخاب کنید، ممکن است ۲۰ نوبت پشت‌سرهم قطعه `I` نیاید! در `_draw_from_bag()`:
```python
if not self.bag:
    self.bag = list(SHAPES.keys())
    random.shuffle(self.bag)
name = self.bag.pop()
```
هر ۷ قطعه داخل یک کیسه بُر می‌خورند و تا کیسه خالی نشود دوباره پر نمی‌شود؛ پس حداکثر فاصله بین دو قطعه `I` فقط ۱۲ نوبت خواهد بود!

### گام ۳: تابع کلیدی `is_valid_position(matrix, px, py)`
تمام قوانین حرکت، چرخش، جاذبه، Ghost Piece و Game Over فقط به این یک تابع متکی هستند:
```python
for r, row in enumerate(matrix):
    for c, val in enumerate(row):
        if not val:
            continue
        nx, ny = px + c, py + r
        if nx < 0 or nx >= COLS or ny >= ROWS:
            return False
        if ny >= 0 and self.board[ny][nx] is not None:
            return False
return True
```
- `enumerate()` هم اندیس و هم مقدار را هم‌زمان می‌دهد.
- فقط خانه‌هایی که `val == 1` هستند بررسی می‌شوند (خانه‌های `0` ماتریس قطعه فضای خالی‌اند).

### گام ۴: Wall-Kick و سایه محل فرود (Ghost Piece)
- **Wall-Kick در `rotate()`:** وقتی قطعه `I` کنار دیوار راست است، اگر در جای فعلی بچرخد از دیوار بیرون می‌زند. حلقه `for kick_x in (0, -1, 1, -2, 2):` بررسی می‌کند آیا با ۱ یا ۲ خانه جابه‌جایی افقی چرخش مجاز می‌شود یا نه!
- **Ghost Piece در `get_ghost_y()`:**
```python
gy = self.current.y
while self.is_valid_position(self.current.matrix, self.current.x, gy + 1):
    gy += 1
return gy
```
با همین ۳ خط ساده، پایین‌ترین ردیف مجاز پیدا می‌شود و هم برای رسم سایه و هم برای `hard_drop()` استفاده می‌گردد!

### گام ۵: حذف ردیف‌های پر شده و جایگزینی از بالا
```python
remaining = [row for row in self.board if any(cell is None for cell in row)]
cleared = ROWS - len(remaining)
if cleared > 0:
    new_rows = [[None for _ in range(COLS)] for _ in range(cleared)]
    self.board = new_rows + remaining
```
- تابع `any(cell is None for cell in row)` برای ردیف‌هایی که حداقل یک خانه خالی دارند `True` برمی‌گرداند؛ پس ردیف‌های کاملاً پر به‌طور خودکار فیلتر (حذف) می‌شوند و به همان تعداد ردیف خالی جدید به بالای تخته اضافه می‌گردد.

---

## اشتباهات رایج دانشجویان (Common Pitfalls)
1. **کپی نکردن ماتریس هنگام ساخت قطعه جدید:** اگر `matrix = base_matrix` بنویسید (به جای `[row[:] for row in base_matrix]`)، تغییرات روی قطعه ممکن است روی تعریف اصلی `SHAPES` اثر بگذارد.
2. **چرخاندن قطعه مربع `O`:** چرخش مربع تغییری ایجاد نمی‌کند و با `if self.current.name == "O": return` از محاسبه بی‌مورد جلوگیری می‌کنیم.

---

## تمرین‌های پیشنهادی برای دانشجو (Challenges)
1. **سطح ساده:** قابلیت **Hold Piece** (ذخیره یک قطعه با کلید `C` و تعویض آن با قطعه فعلی) را اضافه کنید.
2. **سطح متوسط:** کلید چرخش پادساعت‌گرد (`Z`) را با فرمول `[list(row) for row in zip(*self.matrix)][::-1]` اضافه کنید.
3. **سطح پیشرفته:** سیستم **Lock Delay** (۰.۴ ثانیه فرصت جابه‌جایی پس از رسیدن قطعه به کف قبل از قفل شدن) و حرکت سریع پیوسته (DAS) پیاده‌سازی کنید.
