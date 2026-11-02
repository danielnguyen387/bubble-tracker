# Lý thuyết đầy đủ: từ camera đến lưu lượng khí rò rỉ

Tài liệu này dùng để **bảo vệ đồ án**: mỗi phần trả lời một câu hỏi mà giảng viên có thể hỏi (hệ thống làm gì, vì sao chọn cách này, công thức ở đâu ra, sai số bao nhiêu, nếu dùng YOLO thì khác gì). Mọi công thức và tham số ghi ở đây **khớp với mã nguồn trong repo** (`bubbletrack.py`, `flow.py`, `run.py`); khi có chỗ nào là giả định hoặc chưa kiểm chứng thì nói thẳng là giả định.

> **Điều quan trọng nhất cần nhớ khi bị hỏi:** hệ thống này **không dùng YOLO và không huấn luyện mô hình nào**. Nó dùng thị giác máy tính *cổ điển* (trừ nền, ngưỡng, hình thái học, phân vùng watershed, theo dõi bằng thuật toán Hungarian). Phần 7 giải thích YOLO là gì, huấn luyện ra sao, và vì sao nhóm **chọn không dùng** (cùng điều kiện nào thì nên chuyển sang). Nói trung thực như vậy an toàn hơn nhiều so với nhận có YOLO rồi bị hỏi về tập huấn luyện.

## Mục lục

1. [Bài toán và cách phát biểu](#1-bài-toán-và-cách-phát-biểu)
2. [Nền tảng ảnh số và camera](#2-nền-tảng-ảnh-số-và-camera)
3. [Phát hiện bọt (detection) từng bước](#3-phát-hiện-bọt-detection-từng-bước)
4. [Theo dõi bọt (tracking)](#4-theo-dõi-bọt-tracking)
5. [Calib: từ pixel ra milimét](#5-calib-từ-pixel-ra-milimét)
6. [Từ bọt ra lưu lượng và cảnh báo rò rỉ](#6-từ-bọt-ra-lưu-lượng-và-cảnh-báo-rò-rỉ)
7. [YOLO và học sâu: lý thuyết, huấn luyện, và vì sao nhóm không dùng](#7-yolo-và-học-sâu-lý-thuyết-huấn-luyện-và-vì-sao-nhóm-không-dùng)
8. [Vật lý của bọt khí](#8-vật-lý-của-bọt-khí)
9. [Sai số, kiểm chứng và giới hạn](#9-sai-số-kiểm-chứng-và-giới-hạn)
10. [Hướng nâng cấp](#10-hướng-nâng-cấp)
11. [Ngân hàng câu hỏi bảo vệ và gợi ý trả lời](#11-ngân-hàng-câu-hỏi-bảo-vệ-và-gợi-ý-trả-lời)
12. [Bảng thuật ngữ](#12-bảng-thuật-ngữ)
13. [Tài liệu tham khảo](#13-tài-liệu-tham-khảo)

---

## 1. Bài toán và cách phát biểu

**Bối cảnh:** trong ngành dầu khí, đường ống hoặc thiết bị ngâm dưới nước có thể rò rỉ khí. Khí thoát ra thành các **bọt nổi lên**. Nếu có camera quan sát thì đếm và đo các bọt đó có thể cho biết **có rò rỉ hay không** và **rò bao nhiêu**.

**Phát biểu bài toán (đầu vào → đầu ra):**

| | |
|---|---|
| Đầu vào | Video (hoặc luồng camera) quay dòng bọt, camera đứng yên; một đoạn có độ dài đã biết trong ảnh để đổi pixel sang mm |
| Đầu ra 1 | Với mỗi bọt: vị trí, đường kính tương đương, vận tốc, ID theo dõi |
| Đầu ra 2 | Thể tích khí đã đi qua một **vạch đếm** theo thời gian, lưu lượng (L/min), tổng khí thoát (mL) |
| Đầu ra 3 | **Cảnh báo rò rỉ** khi lưu lượng > 0 liên tục từ 2 giây trở lên |
| Đầu ra 4 | Ước tính khi giữ nguyên tốc độ: L/giờ, L/ngày (ngoại suy) |

**Chuỗi xử lý (pipeline):**

```mermaid
flowchart LR
  V["Video / camera"] --> L["Đọc khung hình\n(thu nhỏ, cắt vùng đo)"]
  L --> BG["Mô hình nền\n(trung vị theo thời gian)"]
  BG --> D["Phát hiện bọt\n(hiệu nền → ngưỡng → hình thái học → watershed)"]
  D --> T["Theo dõi\n(dự đoán vận tốc không đổi + Hungarian)"]
  T --> F["Tính thể tích + đếm qua vạch\n(flow.py)"]
  F --> R["Lưu lượng, tổng khí,\ncảnh báo rò rỉ, báo cáo"]
```

**Vì sao chia thành detect rồi track?** Detection cho biết *có bọt ở đâu trong một khung hình*. Tracking nối các khung hình để biết *đây là cùng một bọt*, nhờ đó (a) đếm mỗi bọt đúng một lần khi đi qua vạch, (b) tính được vận tốc, (c) lấy đường kính trung vị của cả quỹ đạo thay vì tin một khung hình nhiễu. Cách làm này gọi là **tracking-by-detection**.

---

## 2. Nền tảng ảnh số và camera

### 2.1 Ảnh số

Ảnh là ma trận điểm ảnh (pixel). Ảnh màu có 3 kênh (OpenCV lưu thứ tự **B, G, R**). Ảnh xám (grayscale) mỗi pixel một giá trị 0–255:

`Y = 0,299·R + 0,587·G + 0,114·B` (công thức OpenCV `cvtColor(..., COLOR_BGR2GRAY)`).

Hệ thống chuyển sang xám rồi làm mờ Gaussian 3×3 để giảm nhiễu hạt trước khi so sánh. Dùng ảnh xám là đủ vì bọt khác nền chủ yếu ở **độ sáng** (bọt trong suốt khúc xạ ánh sáng nên sáng hoặc tối hơn nền), và xử lý 1 kênh nhanh gấp ~3 lần.

### 2.2 Camera lỗ kim và vì sao cần "cùng mặt phẳng"

Mô hình lỗ kim: điểm 3D `(X, Y, Z)` chiếu lên ảnh tại `x = f·X/Z`, `y = f·Y/Z` (`f` là tiêu cự tính theo pixel, `Z` là khoảng cách tới camera). Hệ quả cho đồ án:

- Một vật có độ dài thật `L` ở khoảng cách `Z` có độ dài trong ảnh `l = f·L/Z`. **Tỉ lệ mm/pixel `s = L/l = Z/f` phụ thuộc `Z`.**
- Vì vậy vật dùng làm thước phải nằm **cùng khoảng cách tới camera** với dòng bọt (cùng mặt phẳng song song với mặt phẳng ảnh). Nếu thước gần camera hơn dòng bọt 10 % thì `s` lệch 10 %, đường kính lệch 10 %, thể tích (tỉ lệ `s³`) lệch tới ~33 %.
- Đây là nguồn sai số lớn nhất mà thuật toán **không tự phát hiện được**; chỉ có thể giảm bằng cách bố trí thí nghiệm (và nói rõ trong báo cáo).

### 2.3 Biến dạng ống kính và khúc xạ

- **Biến dạng ống kính** (méo thùng/gối) làm `s` thay đổi theo vị trí trong ảnh. Hệ thống **không hiệu chỉnh** (giả định ống kính ít méo, đo ở vùng giữa). Muốn làm chặt hơn thì calib bằng bàn cờ (`cv2.calibrateCamera`).
- **Khúc xạ:** quay qua thành bể/ống kính thì ánh sáng bị bẻ ở bề mặt nước-thủy tinh-không khí, kích thước biểu kiến khác kích thước thật (nước có chiết suất ≈ 1,33; quay qua cửa phẳng thì vật trong nước thường nhìn *to hơn thật* cỡ vài chục phần trăm, mức cụ thể tùy khoảng cách từ camera tới cửa kính và tới vật). Calib bằng thước đặt **trong cùng môi trường** (cùng sau thành kính, trong nước) bù được phần lớn hiệu ứng này; đó là lý do hướng dẫn dặn đặt thước trong cùng mặt phẳng và cùng môi trường với dòng bọt.

### 2.4 fps, thời gian phơi sáng và nhòe chuyển động

- **fps** quyết định bọt dịch bao xa giữa hai khung. Bọt nước-không khí nổi cỡ 0,2–0,3 m/s; ở 24 khung/giây là ~8–12 mm mỗi khung. Nếu bọt dịch **nhiều hơn một đường kính** giữa hai khung thì rất dễ nhận nhầm bọt này thành bọt kia. Hệ thống đánh dấu "video quá chậm" khi trung vị bước dịch mỗi khung > đường kính bọt (cờ `fast` trong `flow.py`).
- **Thời gian phơi sáng dài** làm bọt bị kéo dài thành vệt, đường kính dọc bị đo lớn hơn thật. Quay bằng điện thoại ngoài sáng thường phơi sáng ngắn nên ít bị hơn trong nhà.

---

## 3. Phát hiện bọt (detection) từng bước

Toàn bộ nằm trong lớp `Detector` (`bubbletrack.py`). Nguyên lý: **bọt là thứ khác với nền cố định**. Vì camera đứng yên, nền gần như không đổi nên chỉ cần mô hình nền rồi tìm chỗ khác nền.

### 3.1 Mô hình nền bằng trung vị theo thời gian

`fit()` lấy các khung hình rải đều trong video, tính **trung vị theo từng pixel**:

`B(x, y) = median_t I_t(x, y)`

- **Vì sao trung vị mà không phải trung bình?** Trung bình bị bọt kéo lệch (bọt sáng làm nền sáng lên thành bóng mờ). Trung vị chỉ cần mỗi pixel là **nền trong hơn 50 % số khung hình**; bọt chạy qua rồi đi nên bị loại. (Điểm yếu: nếu một chỗ luôn có bọt, ví dụ ngay miệng phun, nền ở đó chứa bọt; xem phần giới hạn.)
- Sau đó nền được **cập nhật chậm** (`bg_alpha = 0,01`, trung bình trượt hàm mũ) chỉ ở nơi không có bọt, để theo kịp thay đổi ánh sáng.

### 3.2 Hiệu chỉnh độ sáng toàn cục (gain)

Đèn nhấp nháy hoặc camera tự chỉnh phơi sáng làm cả khung sáng/tối lên. `_gain()` lấy **trung vị** của tỉ lệ `I / B` trên lưới thưa rồi lặp 3 lần chỉ giữ các pixel gần giá trị đó (loại pixel là bọt). Ảnh hiệu:

`D(x, y) = | I(x, y) − gain · B(x, y) |`

### 3.3 Ngưỡng thích nghi theo nhiễu

Chọn ngưỡng cố định thì hỏng khi nhiễu thay đổi. Hệ thống ước lượng độ lệch chuẩn nhiễu `σ` từ **phân vị 25 %** của `D`:

`σ = P25(D) / 0,3186`

Giải thích: nếu nhiễu nền là Gaussian `N(0, σ²)` thì `|nhiễu|` có phân phối nửa chuẩn; phân vị 25 % của nó bằng `0,3186·σ`. Dùng phân vị thấp (không dùng trung vị hay độ lệch chuẩn toàn ảnh) để **không bị ảnh hưởng khi có nhiều bọt chiếm diện tích** (đám bọt dày làm trung vị tăng vọt, còn phân vị 25 % thì vẫn nằm trong vùng nền).

Ngưỡng cao: `hi = max(18, 6σ)`. Pixel có `D > hi` là "chắc chắn là bọt".

### 3.4 Hysteresis (ngưỡng kép) cho bọt trong suốt

Bọt trong suốt có **lõi sáng rõ nhưng viền rất mờ**. Nếu chỉ dùng một ngưỡng cao thì chỉ bắt được lõi (đo thiếu đường kính); hạ ngưỡng thì bắt thêm nhiễu. Giải pháp kinh điển của Canny: dùng **hai ngưỡng**.

1. Mask "chắc" = `D > hi`.
2. Mask "yếu" = `D > max(8, 0,5·hi)`.
3. Giữ các vùng "yếu" **có chứa ít nhất một pixel "chắc"**, nhưng loại vùng yếu quá lớn so với phần chắc (`grow_cap = 8` lần) để vệt mờ dài không "chảy" ra.

### 3.5 Hình thái học (morphology)

Hình thái học xử lý ảnh nhị phân bằng một **phần tử cấu trúc** (ở đây hình vuông 3×3):

- **Đóng (closing = giãn rồi co)**: lấp lỗ nhỏ và nối khe hở → ghép các mảnh của một bọt bị vỡ (`close = 2` lần lặp).
- Vẽ lại **contour ngoài rồi tô đầy** (`findContours` + `drawContours`) để lấp lỗ bên trong bọt (lõi trong suốt không bị nhận thành hình vành khuyên).
- **Mở (opening = co rồi giãn)**: xóa chấm nhiễu nhỏ.

### 3.6 Thành phần liên thông (connected components)

`connectedComponentsWithStats` (8 láng giềng) gán nhãn từng cụm pixel. Cụm nhỏ hơn `min_area = 20` pixel bị loại. Cụm chạm mép khung được gắn `edge = True` (bọt bị cắt dở, không đáng tin về kích thước).

### 3.7 Tách bọt dính nhau: biến đổi khoảng cách + watershed

Hai bọt chạm nhau thành một cụm lớn → đếm thiếu và đo sai. `_split()`:

1. **Biến đổi khoảng cách (distance transform, chuẩn L2):** mỗi pixel trong cụm nhận giá trị = khoảng cách tới pixel nền gần nhất. Tâm mỗi bọt tròn là một **đỉnh** của bản đồ này.
2. Lấy các vùng `dist ≥ 0,75·dmax` làm **hạt giống (marker)**; mỗi hạt giống là một bọt.
3. **Watershed** (đường phân thủy): coi bản đồ khoảng cách như địa hình, "đổ nước" từ các hạt giống; nơi hai vùng nước gặp nhau là ranh giới tách.
4. **Bảo vệ:**
   - Cụm quá nhỏ (`dmax < 4`) hoặc **thon dài** (`major/minor > 2,5`, ví dụ bọt dài Taylor/slug) thì **không tách**, giữ nguyên.
   - Nếu phần nhỏ nhất sau tách `< 20 %` tổng diện tích thì coi là **tách sai** (mảnh vụn) và hủy tách.

### 3.8 Ghép mảnh của một bọt (`_merge`)

Bọt trong suốt đôi khi vỡ thành **phần sáng phía trên + vầng mờ lưỡi liềm phía dưới**. `_merge` ghép hai mảnh nếu: mảnh nhỏ < 60 % mảnh lớn, khoảng cách ≤ 25 % đường kính, và **bao lồi (convex hull)** của phần ghép vẫn tròn (`major/minor ≤ 1,7`) và không to hơn 1,7 lần mảnh lớn. Chỉ làm khi có ≤ 40 phát hiện (cảnh dày thì bỏ qua vì chi phí O(n²) và theo dõi từng bọt đã vô nghĩa).

### 3.9 Đo hình dạng bằng mô-men: elip tương đương

Từ tập pixel của một bọt, lấy **tâm** `(cx, cy)` và **ma trận hiệp phương sai** `C` của tọa độ pixel. Trị riêng `λ₁ ≥ λ₂`, vectơ riêng cho hướng. Với elip đặc có bán trục `a`, phương sai dọc trục = `a²/4`, nên **trục dài toàn phần = 4·√λ₁**, trục ngắn = `4·√λ₂` (đúng như trong `_blob_stats`). Thêm:

- **Đường kính tương đương** `d = √(4·A/π)` (đường kính hình tròn có cùng diện tích `A`).
- **Góc** nghiêng của trục dài.

Cách này (phân tích thành phần chính / mô-men bậc 2) ổn định hơn "khung chữ nhật bao" vì không phụ thuộc xoay.

### 3.10 Phân loại chế độ dòng (rule-based)

`RegimeClassifier` gán nhãn **bubbly / slug / churn** theo cửa sổ trượt 2 giây:

| Chế độ | Dấu hiệu dùng | Ý nghĩa |
|---|---|---|
| **churn** | tỉ lệ khí (void fraction, diện tích mask / khung) trung bình > 0,30 | hỗn loạn, dày đặc |
| **slug** | bọt thon dài **và dày** (cạnh ngắn > 8 % bề ngang) có chiều dài > 25 % bề ngang, chiếm ≥ 40 % thời gian cửa sổ | bọt dài như viên đạn |
| **bubbly** | còn lại | bọt nhỏ rời |

Đây là luật tay (heuristic), ngưỡng chỉnh theo dữ liệu tổng hợp, **chưa kiểm chứng trên thực địa** (code ghi rõ điều này).

---

## 4. Theo dõi bọt (tracking)

Lớp `Tracker` (`bubbletrack.py`). Mỗi bọt đang theo dõi (track) giữ: vị trí, vận tốc, đường kính, số lần thấy (`hits`), số khung mất (`missed`).

### 4.1 Dự đoán: mô hình vận tốc không đổi

Giả định trong một khoảng thời gian ngắn bọt đi thẳng đều:

`x̂_t = x_{t−1} + v_x · Δt`, `ŷ_t = y_{t−1} + v_y · Δt`

Dùng **thời gian thực `Δt`** (timestamp) chứ không đếm số khung, nên khung bị rớt hay camera giật vẫn đúng. Nếu khoảng trống > 1 s hoặc thời gian lùi (luồng bị ngắt), bắt đầu lại từ đầu.

Đây là phiên bản đơn giản của **bộ lọc Kalman** với trạng thái `(x, y, vx, vy)` và độ lợi cố định (làm trơn mũ `α = 0,4`, lần đầu `α = 1`). Nhóm chọn bản đơn giản vì bọt nổi gần như thẳng, và để dễ giải thích.

### 4.2 Ghép cặp: ma trận chi phí + thuật toán Hungarian

Cần ghép `T` track với `D` phát hiện sao cho tổng chi phí nhỏ nhất. Chi phí giữa track `i` và phát hiện `j`:

`cost(i, j) = ‖vị_trí_dự_đoán_i − vị_trí_j‖ + 1,5 · |d_i − d_j|`

(khoảng cách tâm + phạt chênh đường kính, vì bọt cùng ID không đổi cỡ đột ngột). Chỉ cho phép ghép nếu khoảng cách nằm trong **cổng (gate)**:

`gate = 30 + 0,5·max(d_i, d_j) + 0,2·‖v‖·Δt`

Phép gán tối ưu giải bằng **thuật toán Hungarian (Kuhn–Munkres)**, độ phức tạp `O(n³)`, dùng `scipy.optimize.linear_sum_assignment`. Hungarian tìm phép gán 1–1 tối ưu **toàn cục**; ghép tham lam (mỗi track chọn phát hiện gần nhất) sẽ sai khi hai bọt đi sát nhau.

### 4.3 Vòng đời track

- **Track mới:** phát hiện không ghép được thì sinh ID mới.
- **Xác nhận (`min_hits = 3`):** chỉ track thấy ≥ 3 lần mới được coi là bọt thật (`confirmed`), loại nhiễu thoáng qua.
- **Mất dấu (`max_missed = 8`):** không ghép được thì track "trượt theo dự đoán" tối đa 8 khung rồi bị xóa. Giúp qua được vài khung bị che hoặc không phát hiện.

### 4.4 So sánh với các bộ theo dõi nổi tiếng

| Bộ theo dõi | Ý tưởng | So với đồ án |
|---|---|---|
| **SORT** (Bewley 2016) | Kalman + Hungarian trên IoU của hộp | Gần nhất với đồ án; đồ án dùng khoảng cách tâm + cỡ thay vì IoU vì bọt nhỏ, IoU nhạy |
| **DeepSORT** | SORT + vectơ đặc trưng ngoại hình (CNN) | Cần CNN; bọt gần giống hệt nhau nên ngoại hình ít giúp |
| **ByteTrack** | Dùng cả phát hiện điểm thấp để nối lại | Ý tưởng tương tự hysteresis; sẽ hữu ích nếu dùng YOLO |
| **OC-SORT** (BubbleID dùng) | Sửa lỗi Kalman khi mất dấu lâu | Hữu ích khi bọt bị che |

### 4.5 Điểm yếu

- Bọt **chồng nhau** hoặc **đổi cỡ đột ngột** (vỡ/gộp) → đổi ID (ID switch). Hệ thống đánh dấu track nghi ngờ khi diện tích nhảy > 2 lần giữa hai quan sát liên tiếp.
- Dày đặc (churn): theo dõi từng bọt gần như vô nghĩa. Kiểm chứng tổng hợp cho thấy ở trường hợp này recall chỉ ~0,14, nên chỉ nhãn chế độ dòng là đáng tin.

---

## 5. Calib: từ pixel ra milimét

### 5.1 Nguyên tắc

Người dùng kéo một đoạn trên vật có độ dài thật `L_mm` đã biết; đoạn đó dài `L_px` pixel (tính trên **ảnh gốc**). Khi đó:

`k = L_mm / L_px` (mm trên mỗi pixel gốc)

Mọi kích thước đo bằng pixel nhân với `k` ra mm. Vì hệ thống thu nhỏ ảnh (tới 800 px cạnh dài) để chạy nhanh, hệ số trên ảnh đã thu nhỏ là `k_phân_tích = k / scale`.

### 5.2 Sai số do calib

Sai ±1 px trên đoạn calib dài `L_px` cho sai số tương đối `1/L_px` cho `k`. Vì **thể tích tỉ lệ `k³`**, sai số tương đối thể tích ≈ `3/L_px`. Ví dụ đoạn calib 200 px → sai ~1,5 % thể tích, nên **calib càng dài càng tốt** (vẽ trên vật to). Hệ thống cộng sai số này vào khoảng giá trị hiển thị. Nếu không biết độ dài calib thì giả định sai số thước 1 %.

### 5.3 Kiểm tra hợp lý

Nếu `k` ngoài khoảng 0,0005–5 mm/px thì app hỏi lại (thường là gõ nhầm đơn vị: cm thay vì mm, hoặc kéo nhầm đoạn).

---

## 6. Từ bọt ra lưu lượng và cảnh báo rò rỉ

Phần này nằm trong `flow.py`: các **hàm thuần túy** (không phụ thuộc giao diện) nên kiểm thử được độc lập (`test_flow.py`).

### 6.1 Thể tích một bọt

**Mô hình 1: cầu.** Với đường kính tương đương `D`:

`V = (π/6)·D³`  (tương đương `(4/3)·π·R³` với `R = D/2`)

**Mô hình 2: ellipsoid (mặc định).** Bọt thật lớn hơn ~2 mm bị dẹt (xem phần 8). Với **một camera** ta chỉ thấy bóng chiếu 2D, không biết chiều sâu. Giả định **đối xứng quanh trục đứng**: hai bán trục ngang bằng nhau, nên:

`V = (π/6)·D_ngang²·D_dọc`

với `D_ngang`, `D_dọc` là chiều rộng và chiều cao của elip bóng chiếu. Từ trục dài `major`, trục ngắn `minor` và góc nghiêng `θ` suy ra (xem `proj_dims_px`):

`D_ngang = 2·√((a·cosθ)² + (b·sinθ)²)`, `D_dọc = 2·√((a·sinθ)² + (b·cosθ)²)`, `a = major/2`, `b = minor/2`

**Kiểm tra bằng số:** bọt dẹt 4 mm (ngang) × 2 mm (dọc) có `V = π/6·16·2 = 16,76 mm³`, nhỏ hơn bọt cầu 4 mm (`33,5 mm³`) đúng như trực giác (`test_flow.py` có kiểm tra này). Mô hình hai-camera của She và cộng sự (2022) dùng ellipsoid ba bán trục `V = 4/3·π·a·b·c` vì có thông tin chiều sâu; đồ án một camera phải **giả định** `c = a`.

Thể tích của **cả track** lấy theo **trung vị** các quan sát của bọt đó (chống nhiễu từng khung).

### 6.2 Đếm bọt qua vạch

- Mỗi track chỉ được đếm **một lần**, tại khung đầu tiên tâm bọt vượt vạch (tránh đếm lặp khi bọt lắc quanh vạch; có test `wob`).
- **Hướng đếm tự động:** lấy vận tốc dọc trung vị từng track (ảnh có trục `y` hướng xuống nên bọt nổi lên có `vy < 0`). Nếu ≥ 70 % track cùng hướng thì chỉ đếm hướng đó (bỏ bọt xuất hiện ngược chiều, ví dụ do tuần hoàn); nếu không đủ chứng cứ thì đếm cả hai chiều và nói rõ.
- **Lọc bọt nhỏ:** bọt nhỏ hơn 0,5 mm (mặc định) bị loại khỏi lưu lượng vì thường là nhiễu; vẫn hiện trên video.

### 6.3 Lưu lượng

Lưu lượng tức thời tại thời điểm `t` = tổng thể tích các bọt vừa vượt vạch trong **cửa sổ 1 giây** tính ngược về trước, đổi ra lít, nhân 60 cho ra L/min:

`Q(t) = 60 · (Σ V_i · [t − 1 s < t_i ≤ t]) / 10⁶`  (V tính bằng mm³; 1 L = 10⁶ mm³)

Lưu lượng nhảy lên xuống vì bọt đến từng đợt; số **trung bình cả clip** `Q̄ = tổng thể tích / thời lượng` ổn định hơn và là số dùng cho ước tính L/giờ, L/ngày:

`L/giờ = Q̄·60`, `L/ngày = Q̄·1440` (**ngoại suy**: chỉ đúng nếu rò rỉ giữ nguyên tốc độ như trong clip).

### 6.4 Cảnh báo rò rỉ

Quy tắc: **`Q > 0` liên tục ít nhất 2 giây → cảnh báo**. Vì lưu lượng của một bọt đơn lẻ chỉ giữ > 0 trong đúng cửa sổ 1 s, một bọt lẻ **không** gây báo động; cần dòng bọt đều. Đây là bộ lọc thời gian đơn giản để giảm báo động giả. Ngưỡng 2 s và cửa sổ 1 s là **lựa chọn thiết kế**, chỉnh được (`alert_s`, `win`).

### 6.5 Quy đổi theo độ sâu (tùy chọn)

Bọt ở độ sâu `h` chịu áp suất lớn hơn khí quyển nên nhỏ hơn khi lên mặt nước. Theo khí lý tưởng ở nhiệt độ không đổi (định luật Boyle `PV = hằng`):

`V_1atm = V_h · (P_atm + ρ·g·h) / P_atm`

Ở 10 m nước ngọt, hệ số ≈ **1,968** (`P_atm = 101 325 Pa`, `ρ = 1000`, `g = 9,80665`). Nước biển `ρ = 1025`. Đây là xấp xỉ: bỏ qua nhiệt độ, độ tan của khí, và bọt co giãn khi nổi.

### 6.6 Khoảng giá trị (không phải khoảng tin cậy)

Hệ thống tính **cận dưới/trên trường hợp xấu nhất** khi mọi kích thước bọt sai ±1 px và độ dài calib sai ±1 px. Đây là **phân tích độ nhạy theo giả định**, *không phải* khoảng tin cậy thống kê (không có phân phối xác suất nào được ước lượng). Khoảng này **không** bao gồm khúc xạ, bọt lệch mặt phẳng calib, bọt chồng nhau, sai ID.

---

## 7. YOLO và học sâu: lý thuyết, huấn luyện, và vì sao nhóm không dùng

> Phần này để **trả lời được mọi câu hỏi về YOLO** dù đồ án không dùng nó. Phần 7.7 giải thích quyết định.

### 7.1 Phát hiện đối tượng là gì

**Phân loại ảnh** trả lời "ảnh này là gì". **Phát hiện đối tượng (object detection)** trả lời "có những vật gì, **ở đâu**": với mỗi vật cho ra hộp bao `(x, y, w, h)`, lớp, và độ tin cậy. **Phân đoạn thể hiện (instance segmentation)** cho thêm mặt nạ từng pixel của từng vật (Mask R-CNN). Đồ án cần *kích thước chính xác của từng bọt* nên mặt nạ pixel hữu ích hơn hộp bao.

### 7.2 Hai họ bộ phát hiện

| Họ | Ví dụ | Ý tưởng | Đặc điểm |
|---|---|---|---|
| **Hai giai đoạn** | R-CNN, Fast/Faster R-CNN, Mask R-CNN | Giai đoạn 1 đề xuất vùng nghi ngờ; giai đoạn 2 phân loại + hiệu chỉnh hộp (+ mặt nạ) | Chính xác, chậm hơn |
| **Một giai đoạn** | **YOLO**, SSD, RetinaNet | Một mạng dự đoán trực tiếp hộp + lớp trên toàn ảnh trong một lần chạy | Nhanh, hợp thời gian thực |

### 7.3 YOLO hoạt động thế nào ("You Only Look Once")

1. **Mạng tích chập (CNN)** trích đặc trưng từ ảnh qua nhiều lớp: lớp đầu bắt cạnh/góc, lớp sau bắt hình dạng/vật thể. Cấu trúc thường là **backbone** (trích đặc trưng) → **neck** (trộn đặc trưng nhiều tỉ lệ, ví dụ FPN/PAN) → **head** (dự đoán).
2. Ảnh được chia lưới `S×S` ở nhiều tỉ lệ (stride 8/16/32). Mỗi ô lưới dự đoán: tọa độ hộp, **độ tin cậy có vật** (objectness), và **xác suất từng lớp**.
3. Các phiên bản đầu dùng **anchor box** (hộp mẫu có tỉ lệ cho trước, mạng dự đoán độ lệch so với anchor); các bản mới (YOLOv8 của Ultralytics) dùng **anchor-free** (dự đoán trực tiếp khoảng cách tới 4 cạnh) và **đầu tách** cho phân loại và hồi quy.
4. Một vật thường được nhiều ô dự đoán trùng nhau → **NMS (Non-Maximum Suppression)**: giữ hộp tin cậy cao nhất, xóa các hộp trùng với nó quá ngưỡng **IoU**.

**IoU (Intersection over Union)** `= diện tích giao / diện tích hợp` của hai hộp, nằm trong [0, 1]; dùng để so sánh hộp dự đoán với hộp thật và để NMS.

### 7.4 Hàm mất mát (loss)

Mạng được huấn luyện bằng cách giảm tổng loss giữa dự đoán và nhãn thật, thường gồm:

- **Loss hồi quy hộp:** đo sai lệch hộp, dạng IoU-loss (GIoU, DIoU, **CIoU**) tính cả diện tích chồng lấn, khoảng cách tâm và tỉ lệ cạnh; gần đây thêm **DFL** (Distribution Focal Loss).
- **Loss objectness / phân loại:** thường là **cross-entropy nhị phân** (BCE) hoặc **focal loss** (giảm trọng số ví dụ dễ để mạng tập trung vào ví dụ khó, nhất là khi nền chiếm áp đảo).

### 7.5 Quy trình huấn luyện đầy đủ (nếu làm với bọt)

1. **Thu thập dữ liệu:** quay nhiều video bọt ở nhiều điều kiện (nền, ánh sáng, mật độ bọt, cỡ bọt, camera khác nhau). Càng đa dạng thì càng tổng quát.
2. **Gán nhãn:** vẽ hộp (hoặc đa giác nếu phân đoạn) quanh *từng bọt* bằng công cụ như **CVAT, LabelImg, Roboflow, Label Studio**. Đây là bước **tốn công nhất**: một khung có 50 bọt thì 50 hộp. Cần quy ước nhất quán (bọt bị cắt dở có gán nhãn không, bọt quá nhỏ bao nhiêu pixel thì bỏ).
3. **Chia tập:** thường 70/20/10 hoặc 80/10/10 cho **train / validation / test**. **Phải chia theo video** (cả video vào cùng một tập), không chia ngẫu nhiên khung hình, vì các khung liên tiếp gần như giống nhau → nếu lẫn giữa train và test thì điểm số ảo cao (rò rỉ dữ liệu, *data leakage*).
4. **Tăng cường dữ liệu (augmentation):** lật ngang, xoay nhỏ, đổi độ sáng/tương phản, thêm nhiễu, làm mờ, mosaic (ghép 4 ảnh), scale. Mục tiêu: mô hình không phụ thuộc điều kiện cụ thể.
5. **Khởi tạo bằng trọng số tiền huấn luyện (transfer learning/fine-tuning):** bắt đầu từ mô hình đã học trên COCO rồi huấn luyện tiếp trên dữ liệu bọt; cần ít dữ liệu hơn nhiều so với học từ đầu.
6. **Chọn siêu tham số:** kích thước ảnh (640), batch size, số epoch (50–300), tốc độ học (learning rate) và lịch giảm (cosine), bộ tối ưu (SGD/AdamW), weight decay, **early stopping** khi validation không cải thiện.
7. **Huấn luyện:** ví dụ với Ultralytics: `yolo detect train data=bubbles.yaml model=yolov8s.pt epochs=100 imgsz=640`. Cần GPU; trên CPU rất chậm.
8. **Đánh giá:** xem mục 7.6. Phân tích lỗi: mô hình sót bọt nhỏ? nhầm phản chiếu thành bọt?
9. **Triển khai:** xuất ONNX/TensorRT, chạy trên camera/thiết bị biên.

Ví dụ file `bubbles.yaml`:

```yaml
path: datasets/bubbles
train: images/train
val: images/val
names: {0: bubble}
```

### 7.6 Các độ đo đánh giá

- **Precision** `= TP/(TP+FP)`: trong số mô hình báo, bao nhiêu đúng. **Recall** `= TP/(TP+FN)`: trong số bọt thật, bắt được bao nhiêu.
- **AP (Average Precision):** diện tích dưới đường cong Precision–Recall của một lớp ở một ngưỡng IoU; **mAP@0,5** lấy IoU ≥ 0,5; **mAP@0,5:0,95** lấy trung bình qua nhiều ngưỡng IoU (khắt khe, chuẩn COCO).
- **F1** `= 2PR/(P+R)`.
- **Độ đo theo dõi:** **MOTA** `= 1 − (FN + FP + IDsw)/GT` và **IDF1**. Đồ án `validate.py` báo Precision, Recall, số lần đổi ID, MOTA, sai số kích thước và vận tốc (trên dữ liệu tổng hợp).
- Với đồ án đo lưu lượng, **mAP không phải đích cuối**: cái cần là sai số của **thể tích tích lũy**, nên phải đối chiếu với **lưu lượng kế/ống đong** trong thí nghiệm có đo đối chứng.

### 7.7 Vì sao đồ án KHÔNG dùng YOLO (lập luận để trả lời)

| Lý do | Giải thích |
|---|---|
| **Không có dữ liệu có nhãn** | YOLO cần hàng nghìn bọt được vẽ hộp bằng tay. Nhóm không có bộ dữ liệu bọt dầu-khí có nhãn; các bộ công khai (HZDR, BubMask…) là **bể tĩnh/đám bọt**, khác miền ứng dụng. |
| **Cần kích thước, không chỉ vị trí** | Lưu lượng tỉ lệ `D³`. Hộp bao chữ nhật của bọt nghiêng/dẹt đo đường kính sai; cần **hình dạng thật** (mặt nạ). Phát hiện cổ điển cho thẳng mặt nạ pixel. |
| **Bọt trong suốt** | Bọt gần như vô hình (chỉ thấy viền/điểm sáng), nền nhìn xuyên qua; mô hình huấn luyện trên vật rắn có thể kém. Chưa có bằng chứng YOLO tốt hơn trừ nền cho trường hợp này. |
| **Nền tĩnh, camera cố định** | Đúng điều kiện trừ nền hoạt động tốt, không cần học. |
| **Giải thích được** | Mỗi bước (ngưỡng, hình thái, watershed) giải thích và chỉnh được; mạng sâu là "hộp đen". Với hệ thống an toàn công nghiệp, điều này quan trọng. |
| **Chạy trên máy thường** | Không cần GPU; chạy trên laptop. |

**Khi nào nên chuyển sang học sâu (nói được khi bị hỏi "vậy hạn chế là gì"):** nền động (sóng, camera rung), ánh sáng phức tạp, cần nhận cả phản chiếu/hạt lơ lửng khác bọt, bọt dày đặc chồng nhau (phân đoạn thể hiện như **Mask R-CNN** hoặc **YOLOv8-seg** tốt hơn watershed), hoặc đã có bộ nhãn đủ lớn. Lộ trình nâng cấp: dùng cách cổ điển hiện tại để **gán nhãn bán tự động** (xuất mặt nạ làm nhãn nháp, người sửa), rồi huấn luyện YOLOv8-seg và so sánh công bằng trên tập kiểm thử tách theo video.

### 7.8 Học sâu cho bọt trong tài liệu

- **BubbleID** (Mask R-CNN + OC-SORT, dùng detectron2) và **BubMask** (Mask R-CNN, TensorFlow 1.x) phân đoạn bọt trên ảnh bể.
- **She và cộng sự (2022):** đo bọt khí thoát từ đáy biển bằng camera đôi, mô hình ellipsoid, SORT/Kalman, đếm qua hàng pixel; loại contour nhỏ hơn ~30 px.
- **Hart & Conci (2024, VISAPP):** đo dòng bọt giếng ngoài khơi từ video ROV; sai số báo cáo khoảng 2 % tốc độ nổi, 10 % tần suất bọt, 14 % lưu lượng rò.

(Chi tiết nguồn ở mục 13. Nhóm chỉ đọc phần tóm tắt bài Hart & Conci, không đọc được toàn văn.)

---

## 8. Vật lý của bọt khí

Cần nắm để giải thích **vì sao** bọt dẹt, vì sao vận tốc cỡ đó, và khi nào mô hình cầu sai.

### 8.1 Các số không thứ nguyên

- **Số Reynolds** `Re = ρ·U·d/μ`: tỉ lệ lực quán tính / lực nhớt. Bọt 1–5 mm trong nước nổi ở `Re` ~ 200–1500: quán tính quan trọng.
- **Số Eötvös** `Eo = Δρ·g·d²/σ`: tỉ lệ lực nổi / sức căng bề mặt. `Eo` nhỏ → bọt tròn (sức căng giữ hình); `Eo` lớn → bọt bị dẹt/méo.
- **Số Weber** `We = ρ·U²·d/σ`: quán tính so với sức căng bề mặt.
- **Số Morton** `Mo = g·μ⁴·Δρ/(ρ²·σ³)`: chỉ phụ thuộc tính chất chất lỏng; cho nước tinh khiết rất nhỏ.

(`d` đường kính, `U` vận tốc, `ρ` khối lượng riêng, `μ` độ nhớt, `σ` sức căng bề mặt ≈ 0,072 N/m cho nước-không khí ở ~25 °C, `g` gia tốc trọng trường.)

### 8.2 Hình dạng bọt theo cỡ (nước–không khí, xấp xỉ)

| Đường kính tương đương | Hình dạng | Mô hình thể tích hợp lý |
|---|---|---|
| < ~1 mm | Cầu | Cầu |
| ~1–6 mm | Ellipsoid dẹt (lắc lư) | **Ellipsoid** |
| > ~6–15 mm | Méo, mũ cầu (spherical cap) | Không còn ellipsoid đối xứng; sai số lớn |

Các ngưỡng là xấp xỉ, phụ thuộc độ sạch chất lỏng (chất hoạt động bề mặt làm bọt chậm lại và tròn hơn).

### 8.3 Vận tốc nổi

Với bọt nước–không khí, vận tốc cuối thường **~0,2–0,35 m/s** cho cỡ 1–5 mm (số cụ thể tùy độ sạch của nước), cực đại gần cỡ 2 mm rồi giảm nhẹ khi bọt dẹt và dao động. Đây là **kiểm tra hợp lý** (sanity check): nếu app đo ra vận tốc bọt 5 mm/s hay 5 m/s thì calib hoặc fps sai. (Với video ngâm trong nước chảy, vận tốc đo gồm cả dòng chảy.)

### 8.4 Chế độ dòng hai pha (liên quan nhãn bubbly/slug/churn)

Trong ống đứng, khi tăng lưu lượng khí: **bubbly** (bọt nhỏ rời) → **slug** (bọt dài Taylor choán gần cả ống) → **churn** (hỗn loạn) → **annular** (khí chạy giữa, nước sát thành). Đồ án nhận ra ba chế độ đầu bằng luật hình ảnh.

### 8.5 Khí lý tưởng và đổi đơn vị

`PV = nRT`. Ở nhiệt độ không đổi `PV = hằng`, nên thể tích tỉ lệ nghịch với áp suất tuyệt đối (mục 6.5). Đổi đơn vị: `1 mL = 1000 mm³`, `1 L = 10⁶ mm³`, `1 L/min = 16,67 mL/s`.

---

## 9. Sai số, kiểm chứng và giới hạn

### 9.1 Các nguồn sai số (xếp theo mức nguy hiểm với đồ án)

| Nguồn | Hiệu ứng | Có nằm trong "khoảng giá trị" của app? |
|---|---|---|
| Thước không cùng mặt phẳng với dòng bọt | Sai `k`, thể tích sai ~3× | **Không** |
| Khúc xạ qua thành bể/ống | Sai kích thước biểu kiến | **Không** |
| Bọt chồng nhau, chạm nhau | Đếm thiếu, sai ID, đo cỡ sai | **Không** (chỉ cờ cảnh báo) |
| Giả định đối xứng của mô hình một camera | Thể tích sai tới hàng chục % với bọt méo | **Không** |
| Biên bọt ±1 px | Sai đường kính, thể tích ∝ `D³` | **Có** |
| Độ dài calib ±1 px | Sai `k`, thể tích ∝ `k³` | **Có** |
| fps quá thấp so với tốc độ bọt | Nhận nhầm bọt | Cờ cảnh báo `fast` |
| Nhiễu / hạt lơ lửng bị nhận là bọt | Đếm dư | Một phần (lọc bọt < 0,5 mm) |

### 9.2 Những gì đã kiểm chứng (và những gì chưa)

**Đã kiểm chứng:**
- `test_flow.py`: 14 nhóm kiểm thử đơn vị cho phần tính toán (thể tích cầu/ellipsoid đối chiếu giá trị tay, đếm một lần, ngưỡng 2 s, hướng, lọc bọt nhỏ, cờ nghi ngờ, cờ nhanh, cận sai số, hệ số độ sâu 1,968, ngoại suy giờ/ngày, track ngắn).
- `validate.py`: chạy trên **video tổng hợp** có sự thật nền (ground truth) do `synth.py` sinh; kết quả trong `VALIDATION.md`:

| Trường hợp | Precision | Recall | Đổi ID | MOTA |
|---|---|---|---|---|
| bubbly sạch | 1,00 | 0,91 | 6 | 0,91 |
| bubbly nhiễu (σ=10) | 0,99 | 0,91 | 11 | 0,90 |
| bubbly ánh sáng giảm 30 % | 1,00 | 0,86 | 12 | 0,85 |
| bubbly rớt 1/7 khung | 1,00 | 0,93 | 6 | 0,93 |
| slug | 1,00 | 0,97 | 0 | 0,97 |
| churn (dày, chồng nhau) | 0,66 | 0,14 | — | −0,04 |

- Phép thử giao diện tự động 48 kiểm tra (đi qua cả 4 bước, xuất báo cáo, tổng khớp CSV).

**Chưa kiểm chứng (phải nói thật):**
- **Chưa so với số đo thật** (lưu lượng kế, ống đong thể tích) trên video thực. Các số lưu lượng trên video mẫu chỉ là **minh họa** (calib giả định 20 mm trên 200 px).
- Ngưỡng của bộ phân loại chế độ dòng chỉnh trên dữ liệu tổng hợp.
- Trên 3 video mẫu khó (bọt rất nhỏ/dày) bộ phát hiện cho **hàng trăm phát hiện mỗi khung** (nhiều khả năng lẫn nhiễu hạt); chưa chỉnh riêng.
- Dữ liệu tổng hợp **cùng nguồn** với thiết kế tham số nên điểm cao ở đó **không chứng minh** hoạt động tốt ngoài thực địa.

### 9.3 Cách thiết kế thí nghiệm kiểm chứng (nếu thầy cô hỏi "vậy làm sao biết đúng")

1. Dựng bể nước + ống nhỏ phun khí qua **lưu lượng kế** (hoặc bơm xi-lanh thể tích biết trước, ví dụ bơm 5 mL trong 30 s).
2. Đặt **thước chuẩn** (thước kẻ, đường kính ống) cùng mặt phẳng với dòng bọt, chụp calib.
3. Quay ở vài mức lưu lượng, nền sáng đều (đèn nền).
4. So sánh thể tích app đo với thể tích bơm: tính **sai số tương đối** `|V_app − V_thật| / V_thật` và vẽ theo mức lưu lượng.
5. Lặp nhiều lần để có trung bình và độ lệch chuẩn (khoảng tin cậy **thống kê** thật sự).
6. Báo cáo cả trường hợp sai nhiều (bọt chồng, lưu lượng lớn).

---

## 10. Hướng nâng cấp

| Hướng | Lợi | Chi phí |
|---|---|---|
| Hai camera (lập thể) | Có chiều sâu → thể tích ellipsoid đủ 3 bán trục | Thêm phần cứng + calib lập thể |
| Calib ống kính (bàn cờ) | Bù méo | Thêm bước calib |
| YOLOv8-seg / Mask R-CNN | Phân đoạn tốt cảnh dày | Cần dữ liệu có nhãn + GPU |
| Bộ lọc Kalman đầy đủ / OC-SORT | Theo dõi bền hơn | Phức tạp hơn |
| Cảm biến âm thanh phụ (hydrophone) | Xác nhận rò rỉ độc lập | Thêm phần cứng |
| Kiểm chứng với lưu lượng kế | Đưa ra sai số thật | Cần thiết bị |
| Chạy trực tiếp từ camera IP (`run.py --live`) | Giám sát thời gian thực | Đã có chế độ live, cần thử dài hạn |

---

## 11. Ngân hàng câu hỏi bảo vệ và gợi ý trả lời

**Q1. Hệ thống làm gì, một câu?**
Đọc video bọt khí, tìm và theo dõi từng bọt, đổi kích thước pixel ra mm bằng thước calib, tính thể tích khí đi qua một vạch đếm, từ đó ra lưu lượng và cảnh báo khi dòng bọt kéo dài từ 2 giây.

**Q2. Có dùng AI/YOLO không?**
Không huấn luyện mô hình nào. Dùng thị giác máy tính cổ điển. Lý do: không có dữ liệu có nhãn, cần mặt nạ hình dạng để đo kích thước, nền tĩnh nên trừ nền hiệu quả, và giải thích được từng bước. Nếu có dữ liệu thì bước tiếp theo là YOLOv8-seg (mục 7.7).

**Q3. Vì sao dùng trung vị để tạo nền?**
Trung bình bị bọt kéo lệch; trung vị chỉ cần mỗi pixel là nền hơn 50 % thời gian nên bọt chạy qua bị loại.

**Q4. Ngưỡng chọn thế nào, sao không cố định?**
Ngưỡng `max(18, 6σ)`, trong đó `σ` ước lượng từ phân vị 25 % của ảnh hiệu chia 0,3186 (phân vị 25 % của phân phối nửa chuẩn). Thích nghi theo mức nhiễu và bền với cảnh nhiều bọt.

**Q5. Hysteresis để làm gì?**
Bọt trong suốt có lõi rõ và viền mờ. Ngưỡng cao bắt lõi, ngưỡng thấp mở rộng ra viền, nhưng chỉ ở vùng có lõi nên không kéo theo nhiễu.

**Q6. Hai bọt dính nhau tách thế nào?**
Biến đổi khoảng cách tìm tâm từng bọt, đặt làm hạt giống cho watershed. Có bảo vệ: không tách bọt dài, hủy tách nếu có mảnh dưới 20 % diện tích.

**Q7. Theo dõi hoạt động ra sao, Hungarian là gì?**
Dự đoán vị trí kế tiếp bằng vận tốc, tính ma trận chi phí giữa dự đoán và phát hiện, giải bài toán gán tối ưu 1–1 bằng thuật toán Hungarian (O(n³)) với cổng khoảng cách. Tối ưu toàn cục nên hơn ghép "gần nhất".

**Q8. Sao thể tích lại là π/6·D³?**
Thể tích cầu `4/3·π·R³` với `R = D/2` ⇒ `π/6·D³`. Với ellipsoid đối xứng quanh trục đứng `π/6·D_ngang²·D_dọc`.

**Q9. Một camera mà đo thể tích có đáng tin không?**
Chỉ xấp xỉ. Không biết chiều sâu nên phải giả định đối xứng; không thể so với hệ hai camera. Vì vậy app hiển thị khoảng giá trị và cảnh báo giả định, và khẳng định chưa kiểm chứng với số đo thật.

**Q10. Sai số bao nhiêu?**
Với giả định ±1 px ở mọi kích thước và độ dài calib, app tính cận dưới/trên (ví dụ clip mẫu: 0,0997 mL, khoảng 0,0890–0,1114 mL). Đó là **độ nhạy theo giả định**, không phải sai số thống kê; chưa đo sai số thật vì chưa có số đo đối chứng.

**Q11. Vì sao thước phải cùng mặt phẳng?**
`k = Z/f` phụ thuộc khoảng cách. Lệch 10 % khoảng cách thì lệch 10 % đường kính và ~33 % thể tích.

**Q12. Lưu lượng tính ra sao?**
Tổng thể tích bọt vừa vượt vạch trong 1 giây gần nhất, đổi ra L/min. Mỗi bọt đếm một lần. Giá trị trung bình cả clip dùng cho ngoại suy giờ/ngày.

**Q13. Cảnh báo rò rỉ dựa trên gì? Có báo động giả không?**
Lưu lượng > 0 liên tục ≥ 2 s. Một bọt lẻ chỉ giữ lưu lượng > 0 đúng 1 s nên không báo. Vẫn có thể báo giả nếu nhiễu bị nhận là bọt hoặc bọt tuần hoàn qua vạch; ngưỡng 2 s chỉnh được.

**Q14. Mô hình ellipsoid vs cầu, khác nhau bao nhiêu?**
Bọt dẹt 4×2 mm: ellipsoid 16,8 mm³ so với cầu 4 mm là 33,5 mm³, gần gấp đôi. Trên clip mẫu, tổng ellipsoid 0,134 mL so với cầu 0,079 mL, nên lựa chọn mô hình ảnh hưởng lớn.

**Q15. Chạy thời gian thực được không?**
Có chế độ `run.py --live` đọc camera (mã đã có, dùng chung lõi với chế độ video). Nhóm **chưa đo thông lượng khung/giây và chưa chạy live dài hạn**, nên không cam kết số liệu thời gian thực. Giao diện hiện chỉ làm việc theo video; live chạy bằng dòng lệnh.

**Q16. Nếu camera rung hoặc nền chuyển động?**
Trừ nền sẽ hỏng (mọi thứ thành "bọt"). Cần cố định camera hoặc ổn định ảnh, hoặc chuyển sang mô hình học sâu.

**Q17. Dữ liệu từ đâu? Có vi phạm bản quyền không?**
Video thật là clip stock miễn phí (Mixkit/Pixabay/Pexels, cho phép dùng), một clip bọt qua bó ống trên Zenodo (bản ghi 15479388, CC BY 4.0) và video tổng hợp tự sinh. Video bên thứ ba **không** đưa vào repo mà tải bằng script; xem README mục Nguồn.

**Q18. Phần nào do nhóm tự làm, phần nào dùng thư viện?**
Tự viết: logic phát hiện (ghép các bước cổ điển), tracker, mô hình thể tích, đếm, cảnh báo, giao diện, báo cáo. Dùng thư viện: OpenCV (xử lý ảnh), NumPy/SciPy (tính toán, Hungarian), Pillow, Tkinter. Công cụ AI lập trình được dùng hỗ trợ phát triển (ghi trong README).

**Q19. Em làm gì trong nhóm?**
Phần camera/thị giác: phát hiện, theo dõi, đo kích thước và lưu lượng, giao diện. (Điền vai trò các bạn khác ở file kế hoạch slide/poster.)

**Q20. Hạn chế lớn nhất?**
Chưa đối chiếu với số đo thật; một camera nên thể tích là xấp xỉ; cảnh bọt dày/trong suốt khó; thước phải cùng mặt phẳng.

**Q21. Nếu có thêm thời gian?**
Dựng thí nghiệm với lưu lượng kế, calib ống kính, thử hai camera, thu bộ dữ liệu có nhãn để so YOLOv8-seg.

**Q22. Mã mở nguồn đã tham khảo gì?**
BubbleID, BubMask, bộ dữ liệu HZDR, trackpy, và hai bài báo (She 2022; Hart & Conci 2024). Nhóm chỉ đọc, không chạy hay sao chép mã của các dự án đó.

---

## 12. Bảng thuật ngữ

| Thuật ngữ | Giải nghĩa ngắn |
|---|---|
| Pixel | Điểm ảnh |
| fps | Số khung hình mỗi giây |
| Trừ nền (background subtraction) | Tìm vật chuyển động bằng hiệu giữa ảnh và nền cố định |
| Ngưỡng (threshold) | Giá trị chia "có / không" |
| Hysteresis | Dùng hai ngưỡng (cao để chắc chắn, thấp để mở rộng) |
| Hình thái học | Phép co/giãn/đóng/mở trên ảnh nhị phân |
| Thành phần liên thông | Cụm pixel nối liền nhau |
| Biến đổi khoảng cách | Mỗi pixel nhận khoảng cách tới nền gần nhất |
| Watershed | Phân vùng như đổ nước vào địa hình |
| Mô-men / hiệp phương sai | Số đặc trưng hình dạng từ tọa độ pixel |
| Đường kính tương đương | Đường kính hình tròn cùng diện tích |
| Tracking-by-detection | Phát hiện từng khung rồi nối thành quỹ đạo |
| Hungarian | Thuật toán gán 1–1 chi phí nhỏ nhất |
| Kalman | Bộ lọc dự đoán–hiệu chỉnh cho trạng thái động |
| ID switch | Hai bọt bị đổi nhãn cho nhau |
| MOTA | Độ chính xác theo dõi đa vật thể |
| IoU | Giao chia hợp của hai hộp |
| NMS | Loại hộp trùng lặp |
| mAP | Trung bình AP qua các lớp/ngưỡng |
| Fine-tuning | Huấn luyện tiếp từ trọng số có sẵn |
| Calib | Hiệu chuẩn tỉ lệ pixel → mm |
| Ellipsoid | Hình elip trong không gian 3 chiều |
| Void fraction | Tỉ lệ diện tích bị khí chiếm |
| Ngoại suy | Suy ra ngoài khoảng đã đo, dựa trên giả định xu hướng giữ nguyên |
| Ground truth | Sự thật nền: giá trị đúng biết trước |

---

## 13. Tài liệu tham khảo

**Bài báo / dự án liên quan bọt khí**
- She, Y. và cộng sự (2022). Đo bọt khí thấm đáy biển bằng camera đôi (ellipsoid, SORT/Kalman, đếm theo hàng pixel). arXiv:2112.07414.
- Hart, L. & Conci, N. (2024). Đo dòng bọt từ giếng ngoài khơi bằng video ROV. VISAPP 2024. *(chỉ đọc phần tóm tắt)*
- **BubbleID** — Mask R-CNN + OC-SORT cho phân đoạn và theo dõi bọt (detectron2).
- **BubMask** — Mask R-CNN cho phân đoạn bọt (TensorFlow 1.x).
- Bộ dữ liệu bọt **HZDR** (Helmholtz-Zentrum Dresden-Rossendorf), CC BY 4.0, trên Zenodo.
- **trackpy** — thư viện theo dõi hạt, tài liệu về tìm kiếm thích nghi và bộ dự đoán.

**Thuật toán nền tảng**
- Kuhn, H. W. (1955). The Hungarian method for the assignment problem.
- Bewley, A. và cộng sự (2016). Simple Online and Realtime Tracking (SORT). ICIP.
- Wojke, N. và cộng sự (2017). Simple Online and Realtime Tracking with a Deep Association Metric (DeepSORT).
- Zhang, Y. và cộng sự (2022). ByteTrack: Multi-Object Tracking by Associating Every Detection Box.
- Cao, J. và cộng sự (2023). Observation-Centric SORT (OC-SORT).
- Meyer, F. (1994). Topographic distance and watershed lines. Signal Processing.
- Canny, J. (1986). A computational approach to edge detection (hysteresis thresholding).
- Redmon, J. và cộng sự (2016). You Only Look Once: Unified, Real-Time Object Detection. CVPR.
- He, K. và cộng sự (2017). Mask R-CNN. ICCV.
- Lin, T.-Y. và cộng sự (2014). Microsoft COCO: Common Objects in Context.
- Ultralytics YOLOv8 — tài liệu huấn luyện/suy luận.

**Thư viện sử dụng**
- OpenCV, NumPy, SciPy, Pillow, Tkinter (Python 3.11).

**Sách / giáo trình gợi ý**
- Gonzalez, R. & Woods, R. *Digital Image Processing*.
- Szeliski, R. *Computer Vision: Algorithms and Applications* (bản miễn phí trực tuyến).
- Clift, R., Grace, J. R., Weber, M. E. *Bubbles, Drops, and Particles* (vật lý bọt).
