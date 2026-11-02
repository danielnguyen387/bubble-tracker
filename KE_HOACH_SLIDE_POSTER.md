# Kế hoạch thuyết trình: Slide Canva + Poster Canva

Tài liệu này là **kịch bản và bố cục** để làm slide và poster trên Canva giới thiệu sản phẩm *Bubble Tracker* cho giảng viên nhiều khoa khác nhau. Nhóm 4 người; người viết tài liệu này phụ trách **phần camera / thị giác máy tính** (phát hiện bọt, đo, tính lưu lượng, giao diện). Các chỗ có dấu `[...]` là thông tin của nhóm, hãy điền vào.

> **Nguyên tắc cả buổi:** người nghe ở nhiều khoa nên **không biết thuật ngữ**. Mỗi ý phải nói được bằng một ví dụ đời thường trước, rồi mới đến thuật ngữ. Mọi con số đưa lên slide phải kèm câu "đây là minh họa / chưa đối chiếu số đo thật" khi đúng như vậy. Nói trung thực về hạn chế được điểm cao hơn là bị hỏi bắt lỗi.

## Mục lục

1. [Thông điệp cốt lõi](#1-thông-điệp-cốt-lõi)
2. [Phân vai nhóm 4 người](#2-phân-vai-nhóm-4-người)
3. [Khán giả và điều mỗi khoa quan tâm](#3-khán-giả-và-điều-mỗi-khoa-quan-tâm)
4. [Kịch bản slide (12 slide, ~8–10 phút)](#4-kịch-bản-slide-12-slide-810-phút)
5. [Poster](#5-poster)
6. [Hướng dẫn làm trên Canva](#6-hướng-dẫn-làm-trên-canva)
7. [Màu sắc, chữ, hình ảnh](#7-màu-sắc-chữ-hình-ảnh)
8. [Demo trực tiếp và phương án dự phòng](#8-demo-trực-tiếp-và-phương-án-dự-phòng)
9. [Bài nói mẫu cho phần camera](#9-bài-nói-mẫu-cho-phần-camera)
10. [Câu hỏi thường gặp theo khoa](#10-câu-hỏi-thường-gặp-theo-khoa)
11. [Danh sách việc cần làm và mốc thời gian](#11-danh-sách-việc-cần-làm-và-mốc-thời-gian)

---

## 1. Thông điệp cốt lõi

**Một câu:** *"Chỉ bằng một camera, máy tính đếm và đo từng bọt khí nổi lên để biết có rò rỉ khí hay không và rò bao nhiêu."*

**Ba ý để người nghe nhớ:**

1. **Vấn đề thật:** khí rò rỉ dưới nước (đường ống dầu khí) thường chỉ lộ ra thành chuỗi bọt; phát hiện sớm giúp **an toàn và giảm thất thoát**.
2. **Cách làm gọn:** không cần huấn luyện AI nặng; dùng **thị giác máy tính cổ điển** (trừ nền, tách bọt, theo dõi) + **công thức thể tích** để ra lưu lượng.
3. **Trung thực về độ tin cậy:** đã kiểm thử phần tính toán và dữ liệu tổng hợp; **chưa** đối chiếu với lưu lượng kế thật, nên số đo là *ước lượng có khoảng sai số theo giả định*.

**Tên gọi gợi ý cho sản phẩm:** `Bubble Tracker – Đo lưu lượng khí rò rỉ từ video`.

---

## 2. Phân vai nhóm 4 người

Điền tên và chỉnh vai theo thực tế của nhóm. Bảng dưới là gợi ý chia để mỗi người nói ~2 phút.

| Thành viên | Vai trò (gợi ý) | Slide phụ trách | Thời lượng |
|---|---|---|---|
| **[Tên bạn] – Camera & thị giác máy tính** | Phát hiện, theo dõi, đo bọt; tính lưu lượng; giao diện; kiểm thử | 3, 4, 5, 6, 7 (phần kỹ thuật) | ~4 phút |
| [Thành viên 2] | [vd. bối cảnh dầu khí, yêu cầu, an toàn] | 1, 2, 11 | ~1,5 phút |
| [Thành viên 3] | [vd. thí nghiệm / thu dữ liệu / kiểm chứng] | 8, 9 | ~2 phút |
| [Thành viên 4] | [vd. kết quả, tổng kết, báo cáo, hướng phát triển] | 10, 12 | ~2 phút |

**Quy tắc chuyển giao:** người trước kết bằng một câu dẫn ("…vậy làm sao đo được? Bạn [Tên] sẽ trình bày"), người sau mở bằng một câu nhắc lại ý trước. Người nói không đọc nguyên văn slide.

---

## 3. Khán giả và điều mỗi khoa quan tâm

| Khoa | Họ quan tâm | Nên nhấn mạnh |
|---|---|---|
| **CNTT / Khoa học máy tính** | Thuật toán, độ phức tạp, so với deep learning, kiểm thử | Pipeline, Hungarian, vì sao không YOLO, `test_flow.py`, `validate.py` |
| **Dầu khí / Cơ khí / Hóa** | Vật lý bọt, áp suất, độ chính xác phép đo | Công thức thể tích, quy đổi độ sâu, calib, sai số, thí nghiệm kiểm chứng cần làm |
| **Môi trường** | Phát hiện rò rỉ khí nhà kính/khí độc | Cảnh báo sớm, ước tính L/ngày (có ghi "ngoại suy") |
| **Kinh tế / Quản trị** | Giá trị, chi phí, rủi ro | Một camera rẻ hơn hệ nhiều cảm biến; giảm thất thoát; rủi ro khi báo giả. *Đừng đưa con số tiền nếu nhóm không có nguồn.* |
| **Điện–Điện tử / Tự động hóa** | Cảm biến, thời gian thực | Camera + máy tính; chế độ live; không nối thiết bị điều khiển |
| **Toán / Thống kê** | Mô hình, sai số, kiểm định | Phân tích độ nhạy ±1 px (nói rõ *không phải* khoảng tin cậy), cách thiết kế thí nghiệm có đối chứng |
| **Thiết kế / Truyền thông** | Giao diện, trải nghiệm | Wizard 4 bước, màu cảnh báo, hướng dẫn trong app |

**Cách chiều lòng mọi người:** slide chính dùng ngôn ngữ phổ thông; kỹ thuật sâu để ở **slide phụ lục** (đặt cuối, chỉ mở khi bị hỏi).

---

## 4. Kịch bản slide (12 slide, ~8–10 phút)

Tỉ lệ 16:9. Mỗi slide: **tối đa ~15 từ trên màn hình**, một hình lớn, phần còn lại nằm ở lời nói. Ảnh lấy trong thư mục `docs/images/` của repo.

| # | Tiêu đề trên slide | Hình / nội dung | Lời nói (ý chính) | Người nói |
|---|---|---|---|---|
| **1** | **Bubble Tracker** – Đo khí rò rỉ từ video | Ảnh `s4_results.png` làm nền mờ + tên nhóm, tên môn, giảng viên | Giới thiệu nhóm, sản phẩm một câu. | [TV2] |
| **2** | Vấn đề: khí rò rỉ dưới nước | Hình minh họa đường ống + chuỗi bọt (ảnh stock hoặc vẽ trong Canva) | Rò rỉ khí dưới nước hiện ra thành bọt; cần phát hiện sớm và biết lượng. | [TV2] |
| **3** | Ý tưởng: **đếm bọt = đo khí** | Sơ đồ: Camera → Tìm bọt → Theo dõi → Thể tích → Lưu lượng (icon nối mũi tên) | Mỗi bọt là một "gói khí" nhỏ; biết cỡ và số bọt thì biết lượng khí. | **[Bạn]** |
| **4** | Bước 1 – **Tìm bọt** | Ảnh khung hình có khung vàng quanh bọt (`s3_line.png`) | Vì camera đứng yên, cái gì **khác nền** là bọt. Giống trò "tìm điểm khác nhau". | **[Bạn]** |
| **5** | Bước 2 – **Theo dõi** | Ảnh có vệt đường bay của bọt (`n4_adv.png` cắt phần quỹ đạo) | Gắn "số áo" cho từng bọt qua các khung để mỗi bọt chỉ đếm **một lần**. | **[Bạn]** |
| **6** | Bước 3 – **Đo bằng thước** | Ảnh bước calib (`s2_calibrate.png`) | Kéo một đường trên vật đã biết độ dài → máy đổi pixel ra mm. | **[Bạn]** |
| **7** | Bước 4 – **Từ bọt ra lưu lượng** | Công thức lớn `V = π/6 · D_ngang² · D_dọc` + ảnh bảng kết quả (`s4_results.png`) | Thể tích mỗi bọt → cộng các bọt qua vạch trong 1 giây → L/min. Lưu lượng > 0 suốt 2 giây = **cảnh báo**. | **[Bạn]** |
| **8** | Thử nghiệm / dữ liệu | Ảnh 3–4 video mẫu (khung chụp) + bảng nguồn (Mixkit, Pixabay, Pexels, tổng hợp) | Nhóm thử trên video tổng hợp có đáp án và video thật miễn phí. | [TV3] |
| **9** | Kết quả kiểm thử | Biểu đồ cột Precision/Recall/MOTA từ `VALIDATION.md` + ảnh `flow_chart.png` | Trên dữ liệu tổng hợp: Precision ≈ 1,00; Recall 0,86–0,97; cảnh dày đặc khó. | [TV3] |
| **10** | **Cảnh báo rò rỉ** (demo) | Ảnh khung đỏ "⚠ RÒ RỈ" + chip "CẢNH BÁO" | Khi dòng bọt kéo dài ≥ 2 giây, giao diện chuyển đỏ. Một bọt lẻ không báo. | [TV4] |
| **11** | Trung thực: giới hạn | 4 gạch đầu dòng ngắn (xem dưới) | Một camera nên thể tích là xấp xỉ; chưa đối chiếu số đo thật; thước phải cùng mặt phẳng. | [TV2] |
| **12** | Hướng phát triển + cảm ơn | Lộ trình 3 bước + **mã QR** tới GitHub + Q&A | Thí nghiệm có lưu lượng kế; hai camera; thử YOLOv8-seg khi có dữ liệu có nhãn. | [TV4] |

### Nội dung chi tiết các slide quan trọng

**Slide 3 (bạn trình bày) — sơ đồ:**
`Camera → Tìm bọt → Theo dõi → Đo thể tích → Lưu lượng → Cảnh báo`. Mỗi ô một icon (camera, kính lúp, mũi tên đuổi theo, thước, giọt nước, chuông). Dưới sơ đồ: *"Không cần huấn luyện AI: dùng thị giác máy tính cổ điển."*

**Slide 7 — cách giải thích công thức cho người ngoài ngành:**
"Bọt giống quả bóng. Quả bóng tròn có thể tích π/6 nhân đường kính ba lần. Bọt thật hơi **dẹt** như viên thuốc nên ta nhân hai lần chiều ngang với một lần chiều cao."

**Slide 9 — số liệu (lấy từ `VALIDATION.md`, dữ liệu tổng hợp):**

| Trường hợp | Precision | Recall | MOTA |
|---|---|---|---|
| Bọt thưa, sạch | 1,00 | 0,91 | 0,91 |
| Có nhiễu | 0,99 | 0,91 | 0,90 |
| Ánh sáng giảm 30 % | 1,00 | 0,86 | 0,85 |
| Bọt dài (slug) | 1,00 | 0,97 | 0,97 |
| Dày đặc, chồng nhau | 0,66 | 0,14 | −0,04 |

Ghi chú dưới bảng (bắt buộc): *"Đo trên video tổng hợp; chưa phải độ chính xác ngoài thực địa."*

**Slide 11 — bốn gạch đầu dòng:**
- Một camera ⇒ thể tích là **ước lượng**.
- **Chưa** so với lưu lượng kế thật.
- Thước phải **cùng mặt phẳng** với dòng bọt.
- Cảnh bọt dày đặc, trong suốt: kém tin cậy.

**Slide phụ lục (đặt sau slide 12, ẩn khi trình bày):**
- P1: Sơ đồ pipeline chi tiết (mã Mermaid trong `README.md`).
- P2: Vì sao không YOLO (bảng ở `LY_THUYET.md` mục 7.7).
- P3: Công thức quy đổi độ sâu và hệ số 1,968 ở 10 m.
- P4: Ảnh giao diện Nâng cao (`n4_adv.png`).
- P5: Bảng nguồn dữ liệu và giấy phép.

---

## 5. Poster

**Khổ:** A1 dọc (594 × 841 mm) hoặc A2 (420 × 594 mm). Canva: *Tùy chỉnh kích thước* → 594 × 841 mm. In ở độ phân giải ≥ 150 dpi; ảnh chụp màn hình phóng to sẽ vỡ hạt nên chụp lại giao diện ở cửa sổ phóng to hết cỡ (toàn màn hình) và dùng ảnh gốc, không dùng ảnh đã nén.

**Bố cục lưới 3 cột × 4 hàng (dọc):**

```
┌───────────────────────────────────────────────┐
│ TIÊU ĐỀ LỚN: Bubble Tracker                   │
│ Đo lưu lượng khí rò rỉ từ video bằng 1 camera │
│ Tên nhóm · 4 thành viên · Môn · GVHD · Logo   │
├───────────────┬───────────────┬───────────────┤
│ 1. VẤN ĐỀ     │ 2. Ý TƯỞNG    │ 3. CÁCH LÀM   │
│ (hình ống rò) │ (sơ đồ 6 ô)   │ (4 bước + ảnh)│
├───────────────┴───────┬───────┴───────────────┤
│ 4. GIAO DIỆN (ảnh lớn)│ 5. KẾT QUẢ            │
│ wizard 4 bước,        │ biểu đồ lưu lượng,    │
│ khung vàng, cảnh báo  │ bảng Precision/Recall │
├───────────────────────┼───────────────────────┤
│ 6. TRUNG THỰC: GIỚI   │ 7. HƯỚNG PHÁT TRIỂN   │
│ HẠN (hộp viền vàng)   │ (3 mốc)               │
├───────────────────────┴───────────────────────┤
│ Nguồn dữ liệu · Công nghệ · QR GitHub · Nhóm  │
└───────────────────────────────────────────────┘
```

**Quy tắc:**
- Tiêu đề ≥ 120 pt; tiêu đề mục ≥ 60 pt; nội dung ≥ 28 pt (người đứng cách 1–1,5 m phải đọc được).
- **Mỗi mục tối đa ~40 từ**, còn lại là hình.
- Hình lớn nhất là **ảnh giao diện có khung vàng quanh bọt** và **banner đỏ cảnh báo** vì trực quan nhất.
- Một ô "Trung thực: giới hạn" bắt buộc có (gây thiện cảm với giảng viên khó tính).
- Góc dưới phải: **mã QR** tới repo GitHub (Canva: *Ứng dụng → Mã QR*), kèm chữ "Mã nguồn & tài liệu".
- Footer: nguồn video (Mixkit, Pixabay, Pexels), thư viện (OpenCV, NumPy, SciPy), ghi chú dùng công cụ AI hỗ trợ lập trình (khớp README).

---

## 6. Hướng dẫn làm trên Canva

**Slide:**
1. Canva → *Tạo thiết kế* → **Bản trình bày (16:9)**.
2. Thiết lập **Bộ thương hiệu / Màu & phông** trước (mục 7) để mọi trang đồng bộ.
3. Tạo 1 trang mẫu (nền tối `#0a1020`, tiêu đề trắng, một màu nhấn `#22d3ee`), nhân bản ra 12 trang.
4. Chèn ảnh từ `docs/images/` (tải ảnh lên Canva bằng *Tải lên*).
5. Thêm **chuyển trang nhẹ** (Mờ dần) và **không** dùng hiệu ứng rối mắt.
6. Dán **ghi chú người nói** (cột Notes) từ cột "Lời nói" ở bảng mục 4.
7. Kiểm tra **chế độ trình chiếu**, bật **đồng hồ** (Canva → *Trình chiếu* → *Thời gian*) để tập đúng 8–10 phút.
8. Tải về cả **PDF** (an toàn khi mất mạng) và **PPTX**.

**Poster:**
1. *Tạo thiết kế* → **Tùy chỉnh kích thước** → 594 × 841 mm.
2. Kéo **Hướng dẫn thước** (Canva: *Tệp → Cài đặt → Hiển thị thước và đường kẻ*) tạo lưới 3 cột, lề 25 mm.
3. Đặt khối theo sơ đồ mục 5, dùng **Nhóm** (Ctrl+G) cho từng mục để dịch chuyển dễ.
4. Xuất **PDF in ấn** (*Tải xuống → PDF in ấn*, bật *Vết cắt xén* nếu tiệm in yêu cầu) và một bản **PNG** xem nhanh.
5. In thử một **bản A4 thu nhỏ** để kiểm tra chữ đọc được trước khi in khổ lớn.

**Mẹo:**
- Kiểm tra dấu tiếng Việt hiển thị đúng với phông chọn (gõ thử "Cảnh báo rò rỉ ⚠").
- Ảnh chụp có nền tối: dùng ô viền sáng mảnh để tách khỏi nền poster.
- Không đặt chữ trắng mảnh trên ảnh sáng.
- Dùng đúng **một** phông tiêu đề và **một** phông thân.

---

## 7. Màu sắc, chữ, hình ảnh

**Bảng màu (lấy từ giao diện app để slide nhìn cùng một bộ với sản phẩm):**

| Vai trò | Mã màu | Dùng cho |
|---|---|---|
| Nền chính | `#0a1020` | Nền slide/poster |
| Nền thẻ | `#16213a` | Hộp nội dung |
| Chữ chính | `#e8eefc` | Văn bản |
| Chữ phụ | `#8a9bbd` | Chú thích |
| **Nhấn (xanh lơ)** | `#22d3ee` | Tiêu đề phụ, liên kết, sơ đồ |
| Bình thường | `#34d399` | Trạng thái an toàn |
| Cảnh báo vàng | `#fbbf24` | Lưu ý, giới hạn |
| **Rò rỉ (đỏ)** | `#f87171` | Cảnh báo |

**Chữ:** chọn phông có hỗ trợ tiếng Việt đầy đủ, ví dụ *Be Vietnam Pro*, *Lexend* hoặc *Montserrat* (kiểm tra trong Canva). Tiêu đề đậm, thân chữ thường.

**Hình:**
- Ảnh chụp giao diện: `docs/images/` (`n1_empty`, `s2_calibrate`, `s3_line`, `s4_results`, `n4_adv`, `help`).
- Biểu đồ lưu lượng mẫu: `docs/mau_bao_cao/flow_chart.png` (**ghi chú "số liệu minh họa: calib giả định 20 mm / 200 px"**).
- Video ngắn giao diện: quay màn hình 20–30 giây chạy bước 4 (Windows: `Win + Alt + R`), chèn vào slide 10.
- Icon: thư viện icon của Canva (camera, kính lúp, thước, giọt nước, chuông). Giữ **một** phong cách icon.

---

## 8. Demo trực tiếp và phương án dự phòng

**Mục tiêu demo (90 giây):** chứng minh "bấm 4 bước là ra kết quả và đỏ khi rò rỉ".

**Kịch bản:**
1. Mở app bằng shortcut → màn hình trống có **video mẫu** bấm là chạy.
2. Chọn video mẫu (gợi ý `mixkit_bubbles_isolated_180.mp4`: bọt tách rời nên dễ thấy; hoặc `pixabay_bubbles.mp4`, clip bọt thưa nổi rõ; clip này tải thủ công từ trang Pixabay 342907, xem `examples/real/NGUON_VIDEO.txt`).
3. Bước 2: kéo một đường, nhập `20` (mm) (giải thích đây là calib minh họa).
4. Bước 3: giữ vạch đề xuất, bấm *Đồng ý*.
5. Bước 4: video tự phát, chỉ vào banner xanh → đỏ khi dòng bọt kéo dài.
6. Bấm *Xuất báo cáo*, mở `BAO_CAO.txt`.

**Dự phòng (làm sẵn, bắt buộc):**
- Video quay màn hình toàn bộ quy trình trên (nhúng vào slide 10) phòng khi máy lỗi.
- Ảnh chụp từng bước trong slide.
- Mang file `examples/real/*.mp4` trong USB (video bên thứ ba không có trong repo, tải bằng `python tai_video_mau.py`).
- Phân tích mất từ vài chục giây đến vài phút tùy video (các clip mẫu 30–55 s chạy khoảng 1–2 phút trên máy phát triển): **phân tích trước**, chỉ trình bày kết quả; hoặc dùng video ngắn (bọt thưa) khi demo sống.

**Lưu ý trung thực khi demo:** nói rõ calib trong demo là giả định, kết quả dùng để minh họa chứ không phải số đo thật.

---

## 9. Bài nói mẫu cho phần camera

*(~4 phút. Chỉnh theo văn phong của bạn. Không đọc nguyên văn.)*

**Mở (slide 3, 25 giây):**
"Bài toán của em là: nhìn một đoạn video bọt khí nổi lên, máy tính phải cho biết có bao nhiêu khí đã thoát. Ý tưởng là mỗi bọt như một gói khí nhỏ. Nếu đếm được bọt và đo được cỡ từng bọt thì cộng lại ra lượng khí."

**Slide 4 – tìm bọt (40 giây):**
"Camera đứng yên nên nền hầu như không đổi. Máy tạo một ảnh nền bằng cách lấy giá trị ở giữa của mỗi điểm ảnh qua nhiều khung. Bọt chạy qua rồi đi nên không nằm trong nền. Sau đó cái gì khác nền thì là bọt. Em dùng hai ngưỡng để bắt được cả bọt trong suốt có viền mờ, và một thuật toán tách khi hai bọt dính nhau."

**Slide 5 – theo dõi (35 giây):**
"Mỗi bọt được gắn một số. Từ khung này sang khung sau máy đoán bọt sẽ ở đâu dựa trên tốc độ, rồi ghép bọt dự đoán với bọt thấy bằng thuật toán Hungarian. Nhờ vậy mỗi bọt chỉ được đếm một lần."

**Slide 6 – thước (35 giây):**
"Máy chỉ biết pixel nên cần một vật có độ dài đã biết, ví dụ đường kính ống, để đổi pixel ra milimét. Điều kiện là vật đó phải cùng khoảng cách tới camera với dòng bọt, nếu không phép đo lệch."

**Slide 7 – lưu lượng (55 giây):**
"Với mỗi bọt em tính thể tích theo hình elip đối xứng. Vạch cam là cổng đếm: bọt nào đi qua vạch thì thể tích cộng vào tổng. Lưu lượng là tổng thể tích trong một giây gần nhất. Nếu lưu lượng lớn hơn không liên tục từ hai giây thì chuyển sang cảnh báo rò rỉ. Một bọt lẻ chỉ giữ một giây nên không gây báo động."

**Kết phần của em (20 giây):**
"Em muốn nói rõ: đây là ước lượng từ một camera, chưa đối chiếu với lưu lượng kế thật. Phần kiểm thử em làm gồm 14 nhóm kiểm thử cho phần tính toán và kiểm chứng trên video tổng hợp có đáp án."

**Một câu chốt 10 giây (nếu bị ngắt giờ):**
"Một camera, bốn bước, ra lưu lượng và cảnh báo; trung thực về giới hạn."

---

## 10. Câu hỏi thường gặp theo khoa

> Đáp án đầy đủ hơn ở `LY_THUYET.md` mục 11.

| Câu hỏi | Trả lời ngắn |
|---|---|
| (CNTT) Sao không dùng YOLO? | Không có dữ liệu có nhãn; cần hình dạng chính xác để đo thể tích; nền tĩnh nên trừ nền đủ tốt; giải thích được. Có lộ trình chuyển sang YOLOv8-seg khi có nhãn. |
| (CNTT) Độ phức tạp? | Hungarian `O(n³)` với n là số bọt trong khung (thường ít); xử lý ảnh tuyến tính theo số pixel. |
| (Dầu khí) Sai số bao nhiêu? | Chưa có số đo đối chứng nên **chưa biết sai số thật**; app hiển thị khoảng theo giả định ±1 px. Cách kiểm chứng: bơm thể tích biết trước rồi so sánh. |
| (Dầu khí) Ở độ sâu thì sao? | Có ô nhập độ sâu quy đổi về 1 atm bằng định luật Boyle (10 m nước ngọt ≈ ×1,97). |
| (Môi trường) Phát hiện được khí gì? | Camera chỉ thấy **bọt**, không phân biệt loại khí. |
| (Kinh tế) Chi phí? | Chỉ cần camera + máy tính; nhóm chưa có số liệu chi phí nên không nêu con số. |
| (Toán) Khoảng giá trị có phải khoảng tin cậy? | Không: đó là phân tích độ nhạy theo giả định ±1 px. |
| (Điện) Chạy thời gian thực không? | Có mã chế độ live dùng chung lõi; nhóm chưa đo hiệu năng và chưa chạy dài hạn. |
| (Chung) Phần nào tự làm? | Logic phát hiện/theo dõi/tính lưu lượng/giao diện tự viết; dùng thư viện OpenCV, NumPy, SciPy; có dùng công cụ AI hỗ trợ lập trình. |
| (Chung) Nếu ánh sáng đổi? | Có hiệu chỉnh độ sáng toàn cục; kiểm thử với ánh sáng giảm 30 % vẫn Recall 0,86. |
| (Chung) Camera rung? | Trừ nền sẽ hỏng; cần cố định camera. |

---

## 11. Danh sách việc cần làm và mốc thời gian

Lùi từ ngày báo cáo `[ngày]`.

| Mốc | Việc | Ai |
|---|---|---|
| **T−10 ngày** | Chốt phân vai, nội dung từng slide; mỗi người nộp 3–4 ý chính | Cả nhóm |
| **T−8** | Dựng bộ màu/phông trong Canva; trang mẫu | [TV4] |
| **T−7** | Bạn chụp lại ảnh giao diện chất lượng cao, quay video demo 30 s | **[Bạn]** |
| **T−6** | Bản nháp slide đầy đủ; bản nháp poster | Cả nhóm |
| **T−4** | Tập thử lần 1, bấm giờ; sửa chữ thừa | Cả nhóm |
| **T−3** | Chốt poster, gửi in (thường tiệm in cần 1–2 ngày) | [TV4] |
| **T−2** | Tập thử lần 2 với người ngoài ngành nghe thử và hỏi | Cả nhóm |
| **T−1** | Xuất PDF/PPTX, chép USB, thử máy chiếu, mang theo bản in dự phòng | Cả nhóm |
| **Ngày báo cáo** | Đến sớm 20 phút, thử demo, mở sẵn app và video | Cả nhóm |

**Checklist cuối trước khi nộp:**
- [ ] Mọi con số trên slide có nguồn (file nào, dòng nào).
- [ ] Mọi chỗ minh họa đều ghi "minh họa / chưa đối chiếu số đo thật".
- [ ] Ghi nguồn video và thư viện.
- [ ] Ghi công cụ AI hỗ trợ lập trình đúng như README (kiểm tra quy định môn học).
- [ ] QR tới GitHub quét được (thử bằng 2 điện thoại).
- [ ] Bản PDF slide chạy được khi không có mạng.
- [ ] Mỗi người trả lời được ít nhất 5 câu ở mục 10 và 10 câu ở `LY_THUYET.md` mục 11.
