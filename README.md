# Bubble Tracker

![Python](https://img.shields.io/badge/Python-3.11-blue)
![OpenCV](https://img.shields.io/badge/thị%20giác%20máy%20tính-OpenCV%20%7C%20NumPy%20%7C%20SciPy-4fe3a0)
![GUI](https://img.shields.io/badge/giao%20diện-Tkinter%20(Windows)-22d3ee)
![Status](https://img.shields.io/badge/trạng%20thái-đồ%20án%20học%20tập-fbbf24)

**Đo lưu lượng khí rò rỉ từ video bằng một camera.** Phát hiện và theo dõi từng bọt khí nổi lên, đổi kích thước pixel ra milimét bằng thước calib, tính thể tích khí đi qua một vạch đếm, rồi cho ra **lưu lượng (L/min)**, **tổng khí đã thoát (mL)** và **cảnh báo rò rỉ** khi dòng bọt kéo dài từ 2 giây. Bối cảnh: giám sát rò rỉ khí dưới nước (dầu khí).

![Kết quả bước 4: khung vàng quanh bọt, vạch đếm cam, lưu lượng, cảnh báo](docs/images/s4_results.png)

> **Trung thực ngay từ đầu:** phần mềm **chưa được kiểm chứng với số đo thật** (lưu lượng kế, ống đong). Kiểm thử hiện có chỉ chứng minh phép tính đúng và hệ thống chạy ổn trên video tổng hợp. Chỉ dùng **một camera** nên thể tích là **ước lượng**. Xem mục [Giới hạn](#giới-hạn).

**📖 Tài liệu kèm theo:** [Lý thuyết đầy đủ và câu hỏi bảo vệ](LY_THUYET.md) · [Kế hoạch slide và poster Canva](KE_HOACH_SLIDE_POSTER.md) · [Kết quả kiểm chứng tổng hợp](VALIDATION.md) · [Báo cáo mẫu](docs/mau_bao_cao/BAO_CAO.txt)

## Mục lục

[Tính năng](#tính-năng) · [Kiến trúc](#kiến-trúc) · [Công nghệ](#công-nghệ-sử-dụng) · [Điểm nhấn kỹ thuật](#điểm-nhấn-kỹ-thuật) · [Bắt đầu nhanh](#bắt-đầu-nhanh) · [Cách tính và giả định](#cách-tính-và-giả-định-đọc-kỹ) · [Kiểm thử và kết quả](#kiểm-thử-và-kết-quả) · [Cấu trúc thư mục](#cấu-trúc-thư-mục) · [Quá trình phát triển](#quá-trình-phát-triển) · [Nguồn và bản quyền](#nguồn-dữ-liệu-và-bản-quyền) · [Giới hạn](#giới-hạn) · [Lộ trình](#lộ-trình) · [Khắc phục sự cố](#khắc-phục-sự-cố) · [Nhóm](#nhóm-thực-hiện)

## Tính năng

| Mục | Mô tả |
|---|---|
| **Giao diện 4 bước** | Video → Thước (calib) → Vạch đếm → Kết quả; mỗi bước có hướng dẫn ngắn, ai cũng dùng được. Công cụ chuyên sâu ẩn sau nút "⚙ Nâng cao" |
| **Phát hiện bọt** | Trừ nền theo trung vị, ngưỡng thích nghi theo nhiễu, ngưỡng kép cho bọt trong suốt, tách bọt dính nhau bằng biến đổi khoảng cách + watershed |
| **Theo dõi** | Dự đoán vận tốc không đổi + thuật toán Hungarian, tính theo thời gian thực nên rớt khung không làm hỏng |
| **Đo bằng thước (calib)** | Kéo một đường trên vật đã biết độ dài, nhập mm; kiểm tra hợp lý; nhớ calib nhưng không bao giờ tự áp sang video khác |
| **Thể tích** | Ellipsoid (mặc định, một camera, giả định đối xứng quanh trục đứng) hoặc cầu; quy đổi độ sâu về 1 atm (tùy chọn) |
| **Lưu lượng và đếm** | Vạch đếm ngang, mỗi bọt đếm đúng một lần, hướng nổi tự nhận; lưu lượng = thể tích qua vạch trong 1 giây gần nhất |
| **Cảnh báo rò rỉ** | Lưu lượng > 0 liên tục ≥ 2 giây → banner đỏ "CẢNH BÁO RÒ RỈ", khung đỏ quanh video, vùng đỏ trên biểu đồ |
| **Ước tính L/giờ, L/ngày** | Ngoại suy từ lưu lượng trung bình của clip (ghi rõ là ngoại suy) |
| **Khoảng giá trị và cờ chất lượng** | Cận dưới/trên theo giả định ±1 px, cờ "track nghi ngờ", "video quá chậm", tỉ lệ thể tích không chắc chắn |
| **Xuất báo cáo** | `BAO_CAO.txt` tiếng Việt, CSV từng bọt, CSV theo khung, biểu đồ lưu lượng, `summary.json` |
| **Chế độ live (dòng lệnh)** | Đọc webcam/RTSP, tự nối lại khi mất luồng, chung lõi với chế độ video |

| Màn hình trống + video mẫu | Bước 2: đo thước | Nâng cao |
|---|---|---|
| ![](docs/images/n1_empty.png) | ![](docs/images/s2_calibrate.png) | ![](docs/images/n4_adv.png) |

## Kiến trúc

```mermaid
flowchart LR
  subgraph Input["Đầu vào"]
    V["Video / webcam / RTSP"]
  end
  subgraph Core["Lõi (bubbletrack.py)"]
    BG["Mô hình nền\n(trung vị theo thời gian)"]
    DET["Detector\nhiệu nền → ngưỡng kép → hình thái học\n→ distance transform + watershed"]
    TRK["Tracker\nvận tốc không đổi + Hungarian"]
    REG["RegimeClassifier\nbubbly / slug / churn"]
    BG --> DET --> TRK --> REG
  end
  subgraph Flow["Tính toán (flow.py, hàm thuần)"]
    VOL["Thể tích: ellipsoid / cầu\n+ quy đổi độ sâu"]
    CNT["Đếm qua vạch\n(1 lần/bọt, hướng tự động)"]
    LEAK["Lưu lượng 1 s\n→ cảnh báo ≥ 2 s"]
    VOL --> CNT --> LEAK
  end
  subgraph UI["Giao diện (gui.py + uikit.py)"]
    W["Wizard 4 bước\nsettings.json"]
    OUT["Báo cáo: TXT · CSV · PNG · JSON"]
  end
  V --> BG
  TRK --> VOL
  LEAK --> W --> OUT
```

Mọi phép đo nằm trong `flow.py` dưới dạng **hàm thuần** (không đụng giao diện), nên kiểm thử độc lập được (`test_flow.py`). Giao diện chỉ gọi các hàm đó.

## Công nghệ sử dụng

| Lớp | Công nghệ | Giấy phép |
|---|---|---|
| Ngôn ngữ | Python 3.11 | PSF |
| Xử lý ảnh | [OpenCV](https://opencv.org) (`opencv-python`) | Apache-2.0 |
| Tính toán | [NumPy](https://numpy.org), [SciPy](https://scipy.org) (`linear_sum_assignment` cho Hungarian) | BSD-3 |
| Giao diện | Tkinter (có sẵn trong Python), [Pillow](https://python-pillow.org), `tkinterdnd2` (kéo-thả, tùy chọn) | PSF / HPND / MIT |
| Dữ liệu cấu hình | `settings.json` (ghi nguyên tử, đọc an toàn khi file hỏng) | – |

Không dùng deep learning và không huấn luyện mô hình nào; lý do ở [LY_THUYET.md, mục 7.7](LY_THUYET.md#77-vì-sao-đồ-án-không-dùng-yolo-lập-luận-để-trả-lời).

## Điểm nhấn kỹ thuật

- **Ngưỡng thích nghi bền với cảnh nhiều bọt:** ước lượng nhiễu từ **phân vị 25 %** của ảnh hiệu (`σ = P25 / 0,3186`, đặc trưng của phân phối nửa chuẩn), không bị kéo lệch khi bọt chiếm nhiều diện tích.
- **Bọt trong suốt:** ngưỡng kép (hạt giống sáng được nở ra viền mờ, có chặn `grow_cap`) và ghép mảnh bằng bao lồi, để một bọt không bị tách thành "điểm sáng + vầng mờ".
- **Tách bọt dính nhau có bảo vệ:** không tách bọt dài (slug), hủy tách nếu có mảnh nhỏ hơn 20 % diện tích.
- **Theo dõi theo thời gian thực** (`Δt` từ timestamp): rớt khung, camera giật không làm hỏng vận tốc.
- **Đếm đúng một lần:** mỗi ID bọt chỉ tính ở khung đầu tiên tâm bọt vượt vạch; bọt lắc quanh vạch không bị đếm lặp (có test).
- **Trung thực về sai số:** khoảng giá trị theo giả định ±1 px *được ghi rõ không phải khoảng tin cậy thống kê*; cờ chất lượng (track nghi ngờ, video quá chậm).
- **An toàn với người dùng:** calib không tự áp sang video khác; giá trị nhập sai (độ sâu, mm/px) có kiểm tra; `settings.json` hỏng thì quay về mặc định.
- **Tối ưu việc đọc video:** giải mã tuần tự một lượt (tìm khung kiểu seek làm video 4K chậm ~1,5 s mỗi khung), tự thu nhỏ còn 800 px, giới hạn RAM 1,2 GB.

## Bắt đầu nhanh

**Yêu cầu:** Windows, Python 3.11.

```bash
pip install -r requirements.txt
python tai_video_mau.py        # (tùy chọn) tải 5 video bọt mẫu vào examples/real/
python gui.py                  # mở giao diện; hoặc bấm đúp mo_giao_dien.bat
```

Có thể kèm đường dẫn video: `python gui.py clip.mp4`. Phím tắt: `Space` phát/dừng, `←` `→` từng khung.

### 4 bước

1. **Video:** bấm "＋ Thêm video", kéo-thả file, hoặc bấm một **video mẫu** ở màn hình trống. Máy tự phân tích (từ vài chục giây đến vài phút tùy video).
2. **Thước (calib):** kéo một đường thẳng trên vật biết độ dài thật (**cùng mặt phẳng với dòng bọt**), nhập số mm. Có thể dùng lại calib lần trước (phải xác nhận) hoặc **bỏ qua** (chỉ đếm bọt, không tính thể tích).
3. **Vạch đếm:** máy đề xuất vạch ở 60 % chiều cao vùng đo; bấm vào video để dời tới nơi mọi bọt đi qua.
4. **Kết quả:** video phát lặp; xem trạng thái, lưu lượng, khí đã thoát, ước tính L/giờ và L/ngày; bấm **Xuất báo cáo**.

Kết quả xuất ra `out/<tên video>/`: `BAO_CAO.txt`, `bubbles.csv`, `detail_per_frame.csv`, `flow_over_time.csv`, `flow_chart.png`, `summary.json`. Ví dụ có sẵn trong [`docs/mau_bao_cao/`](docs/mau_bao_cao/) (calib 20 mm trên 200 px là **giả định minh họa**, không phải số đo thật).

### Dòng lệnh (CLI)

```bash
python run.py clip.mp4 --out out                  # offline: annotated.mp4, tracks.csv, summary.json
python run.py clip.mp4 --out out --mm-per-px 0.1  # thêm mm và mm/s (chỉ khi đã calib)
python run.py 0 --live                            # webcam; hoặc rtsp://... / http://... ; q để thoát
python run.py rtsp://cam/stream --live --no-display --retries 20   # không giao diện
python validate.py                                # kiểm chứng trên video tổng hợp → VALIDATION.md
python test_flow.py                               # kiểm thử phần tính toán
```

Tùy chọn: `--scale` (thu nhỏ khung, 0 = tự động), `--roi auto` hoặc `--roi x0,y0,x1,y1` (vùng đo, tỉ lệ 0–1; `auto` bỏ mặt nước gợn sóng ở trên), `--crop-top F`, `--close N` (nối mảnh bọt trong suốt).

**Chế độ live:** ~60 khung đầu học nền ("warming up"), mốc thời gian lấy theo đồng hồ nên rớt khung không làm sai vận tốc, mất luồng thì thử lại mỗi giây, quá `--retries` thì thoát mã 2 và vẫn ghi kết quả dở dang. Khoảng trống > 1 s sẽ đặt lại bộ theo dõi. Nhóm **chưa đo hiệu năng và chưa chạy live dài hạn**.

## Cách tính và giả định (đọc kỹ)

- **Thể tích** (mặc định ellipsoid): `V = π/6 × D_ngang² × D_dọc`, lấy từ elip xấp xỉ bọt; giả định bọt đối xứng quanh trục đứng. **Một camera không đo được chiều sâu**, nên độ chính xác không thể so với hệ hai camera. Chọn "Cầu" (`V = π/6 × D³`) trong Nâng cao nếu muốn. Mỗi bọt dùng số đo **trung vị** qua cả quá trình theo dõi.
- **Đếm:** mỗi ID bọt tính **một lần** khi tâm bọt vượt vạch; hướng nổi chủ đạo tự nhận từ vận tốc dọc trung vị (không đủ bằng chứng thì đếm cả hai chiều và nói rõ). Bọt nhỏ hơn 0,5 mm (sau calib) bị loại khỏi lưu lượng nhưng vẫn hiện trên video.
- **Lưu lượng** = thể tích bọt vượt vạch trong 1 s gần nhất, đổi ra L/min. **Rò rỉ** = lưu lượng > 0 liên tục ≥ 2 s (một bọt lẻ không đủ).
- **L/giờ, L/ngày** là **ngoại suy** từ lưu lượng trung bình của clip (chỉ đúng nếu rò rỉ giữ nguyên tốc độ), không phải dự báo.
- **Khoảng giá trị** là cận dưới/trên theo **giả định** sai số ±1 px ở mọi kích thước bọt và độ dài đường calib. **Không phải khoảng tin cậy thống kê**; khúc xạ, bọt lệch mặt phẳng calib, bọt chồng nhau, lỗi theo dõi không nằm trong khoảng này.
- **Độ sâu** (mặc định 0 m): `V_mặt_nước = V × (P_atm + ρgh) / P_atm` (khí lý tưởng, nhiệt độ không đổi; 10 m nước ngọt ≈ ×1,97). Có tùy chọn nước biển (ρ = 1025).
- **Đơn vị:** mm/pixel tính theo **ảnh gốc** (hệ thống tự chia cho hệ số thu nhỏ). Thước chỉ đúng ở mặt phẳng đo; khúc xạ qua thành ống và bọt lệch mặt phẳng **không** được hiệu chỉnh.
- Đầy đủ công thức và chứng minh ở [LY_THUYET.md](LY_THUYET.md).

## Kiểm thử và kết quả

| Kiểm thử | Phạm vi | Kết quả |
|---|---|---|
| `python test_flow.py` | 14 nhóm kiểm thử cho `flow.py`: thể tích cầu/ellipsoid (đối chiếu giá trị tay, 4×2 mm = 16,755 mm³), đếm một lần, ngưỡng 2 s, hướng nổi, lọc bọt nhỏ, track nghi ngờ, video quá chậm, cận sai số, hệ số độ sâu 1,968, ngoại suy giờ/ngày, track ngắn | `test_flow: all OK` |
| `python validate.py` | Phát hiện + theo dõi trên video **tổng hợp** có đáp án (`synth.py`) | Xem bảng dưới (PASS) |
| Kiểm thử giao diện tự động (48 kiểm tra) | Đi qua 4 bước, calib, vạch đếm, cảnh báo, Nâng cao, xuất báo cáo (tổng CSV khớp bảng điều khiển), calib đã lưu, bỏ qua calib, `settings.json` hỏng | 48/48 đạt khi phát triển. Script chạy tay trong quá trình làm, **không nằm trong repo**; gọi các hàm xử lý chuột chứ chưa click thật trên cửa sổ |

Kết quả `validate.py` (video tổng hợp; **không** phản ánh độ chính xác ngoài thực địa, và ngưỡng phân loại chế độ dòng được chỉnh trên chính dữ liệu này):

| Trường hợp | Precision | Recall | Đổi ID | MOTA |
|---|---|---|---|---|
| bubbly sạch | 1,00 | 0,91 | 6 | 0,91 |
| bubbly nhiễu (σ = 10) | 0,99 | 0,91 | 11 | 0,90 |
| bubbly ánh sáng giảm 30 % | 1,00 | 0,86 | 12 | 0,85 |
| bubbly rớt 1/7 khung | 1,00 | 0,93 | 6 | 0,93 |
| slug (bọt dài) | 1,00 | 0,97 | 0 | 0,97 |
| churn (dày, chồng nhau) | 0,66 | 0,14 | — | −0,04 |

**Trên video thật (không có đáp án, kiểm tra không chính thức):**
- `pixabay_bubbles.mp4`: bọt được tìm và theo dõi khi đã loại mặt nước; bọt trong suốt đôi khi vẫn bị tách thành hai phát hiện nên đếm và kích thước chưa đáng tin tuyệt đối.
- `viscache_2P.mp4` (bọt dày qua bó ống): **hệ thống thất bại** (vùng tối ngẫu nhiên, track vô nghĩa). Bọt dày đặc nằm ngoài phạm vi.
- 3 video mẫu khó (`mixkit_fine_bubbles_178`, `pixabay_sparse_bubbles_31611`, `pexels_dense_bubbles_7565442`): hệ thống chạy hết nhưng cho **hàng trăm phát hiện mỗi khung** (nhiều khả năng lẫn nhiễu hạt); chưa chỉnh riêng cho các clip này.

## Cấu trúc thư mục

| Đường dẫn | Nội dung |
|---|---|
| `gui.py` | Giao diện wizard 4 bước, phát lại, xuất báo cáo |
| `uikit.py` | Thành phần giao diện (nút bo góc, thanh bước, thanh tua, tooltip, cửa sổ hướng dẫn) + `settings.json` an toàn |
| `flow.py` | Thể tích, đếm qua vạch, lưu lượng, cảnh báo, khoảng giá trị (hàm thuần) |
| `bubbletrack.py` | Phát hiện, theo dõi, phân loại chế độ dòng (lõi dùng chung video và live) |
| `run.py` | Dòng lệnh, đọc video, vùng đo tự động |
| `synth.py`, `validate.py`, `VALIDATION.md` | Video tổng hợp có đáp án, kiểm chứng, kết quả |
| `test_flow.py` | Kiểm thử đơn vị cho `flow.py` |
| `tai_video_mau.py` | Tải 5 video mẫu của bên thứ ba |
| `mo_giao_dien.bat` | Mở giao diện bằng đúp chuột |
| `examples/` | `bubbly.mp4`, `slug.mp4`, `churn.mp4` (tổng hợp, tự sinh) và `real/` (video thật, xem `real/NGUON_VIDEO.txt`) |
| `docs/images/`, `docs/mau_bao_cao/` | Ảnh chụp giao diện, báo cáo mẫu |
| `docs/CLAUDE_IMPLEMENTATION_PROMPT.md` | Đề bài đơn giản hóa giao diện đã giao cho công cụ AI lập trình (giữ lại để minh bạch quy trình) |
| `LY_THUYET.md`, `KE_HOACH_SLIDE_POSTER.md` | Lý thuyết và kế hoạch trình bày |
| `settings.json`, `out/` | Sinh khi chạy, không đưa lên GitHub |

## Quá trình phát triển

Mốc thời gian lấy từ lịch sử làm việc và thời điểm sửa file. Giờ dưới đây không ghi vì chỉ có ngày đáng tin.

| Ngày | Mốc | Kết quả |
|---|---|---|
| 07/10/2026 | Đề bài và nghiên cứu tái sử dụng | Chốt hướng: lõi chung cho video và live; thử tận dụng tài nguyên công khai thay vì làm lại |
| 07/10 | Lõi phát hiện + theo dõi | `bubbletrack.py`, `run.py`; video tổng hợp `synth.py` và kiểm chứng `validate.py` |
| 07/10 | Thử trên video thật | Clip Pixabay chạy được; clip bọt dày Zenodo **thất bại** (ghi vào README là ngoài phạm vi) |
| 07/10 | Giao diện đầu tiên | Xem quá trình phân tích, khung vàng có đường kính và tốc độ, xem lại từng khung |
| 07/10 | Sửa theo phản hồi dùng thử | Nạp video chậm (4K ~60 s → giải mã tuần tự 17 s); loại bọt ở mặt nước (vùng đo tự động); khung chỉ bao một nửa bọt (ghép mảnh); nhãn che nhau (nhãn gọn, đẩy nhãn tránh chồng) |
| 07/10 | Calib, lưu lượng, cảnh báo | Calib mm/px bằng đường tham chiếu, thể tích, vạch đếm, L/min, cảnh báo ≥ 2 s, xuất CSV và biểu đồ |
| 02/11/2026 | Kế hoạch đơn giản hóa | Wizard 4 bước cho người không chuyên; giữ nguyên mọi tính năng |
| 02/11 | Nghiên cứu mã nguồn mở và bài báo | Học các ý đáng giá (ellipsoid, hướng nổi, lọc bọt nhỏ, cờ chất lượng, quy đổi độ sâu); **không** chuyển sang Mask R-CNN vì cài khó và chưa có chứng cứ tốt hơn với bọt trong suốt |
| 02/11 | Viết lại `flow.py`, `gui.py`, thêm `uikit.py` | Ellipsoid, hướng tự động, khoảng giá trị, ước tính giờ/ngày, báo cáo tiếng Việt, hướng dẫn trong app, `settings.json`, shortcut Desktop |
| 02/11 | Thiết kế lại giao diện | Thanh bước có vòng tròn, nút bo góc, thanh tua tự vẽ, biểu đồ có lưới, khung đỏ khi rò rỉ, màn hình trống có video mẫu |
| 02/11 | Thêm 5 video mẫu | Mixkit, Pixabay, Pexels (tải bằng `tai_video_mau.py`) |
| 02/11 | Tài liệu nộp bài | Lý thuyết, kế hoạch slide/poster, README, đẩy lên GitHub |

### Lỗi đã gặp và cách xử lý (bài học)

| Hiện tượng | Nguyên nhân | Cách sửa |
|---|---|---|
| Nạp video rất chậm | Tua tới từng khung (seek) trong video 4K ~1,5 s/lần | Giải mã tuần tự một lượt và lưu đệm (17 s cho 4K) |
| Đo sai kích thước sau khi thu nhỏ ảnh | Áp mm/px lên ảnh đã thu nhỏ | Định nghĩa mm/px theo **ảnh gốc**, chia cho hệ số thu nhỏ |
| Cảnh bọt dày: ngưỡng hỏng | Ước lượng nhiễu bằng trung vị bị bọt kéo lệch | Dùng phân vị 25 % và hiệu chỉnh độ sáng lặp |
| Watershed cắt bọt dài thành vụn | Tách cả bọt thon | Không tách bọt dài; hủy tách nếu có mảnh < 20 % |
| Hai bọt dính bị nhận là slug | Luật slug quá lỏng | Slug phải dài **và dày** và có mặt ≥ 40 % cửa sổ 2 s |
| Thanh trượt / bảng chọn gọi lại muộn gây lặp | Tkinter phát sự kiện muộn | So sánh với giá trị hiện tại trước khi xử lý |
| Chữ tiếng Việt không vẽ được lên video | `cv2.putText` không hỗ trợ dấu | Vẽ chữ Việt bằng canvas Tk; nhãn trên video dùng chữ không dấu |
| Một phép kiểm tra giao diện luôn đúng | Điều kiện `or True` do chính tác giả viết | Phát hiện khi rà soát, thay bằng kiểm tra thật |
| Nút "Tiếp" tắt nhưng vẫn sáng | Màu nút chính không đổi khi tắt | Nút tắt luôn dùng màu nền thẻ |

### Công cụ hỗ trợ

Dự án được phát triển có sự hỗ trợ của **trợ lý AI lập trình Claude (Anthropic) qua Claude Code**: viết và sửa mã, chạy kiểm thử, rà soát giao diện, soạn tài liệu theo yêu cầu của nhóm. Nhóm chịu trách nhiệm về nội dung nộp. Bạn nên đối chiếu với quy định môn học về việc dùng công cụ AI.

## Nguồn dữ liệu và bản quyền

Dự án phi thương mại, phục vụ học tập. Bảng ghi **trung thực** từng nguồn dùng ở đâu và có nằm trong repo hay không.

### Video

| Tệp | Nguồn | Có trong repo? | Giấy phép |
|---|---|---|---|
| `examples/bubbly.mp4`, `slug.mp4`, `churn.mp4` | Tự sinh bằng `synth.py` | Có | Của nhóm |
| `mixkit_bubbles_isolated_180.mp4` | [Mixkit #180 "Small bubbles underwater"](https://mixkit.co/free-stock-video/small-bubbles-underwater-180/) | Không (`tai_video_mau.py`) | [Mixkit Stock Video Free License](https://mixkit.co/license/#videoFree) |
| `mixkit_bubble_plume_177.mp4` | [Mixkit #177](https://mixkit.co/free-stock-video/bubbles-underwater-with-black-background-177/) | Không | Mixkit Free License |
| `mixkit_fine_bubbles_178.mp4` | [Mixkit #178](https://mixkit.co/free-stock-video/bubbles-rising-in-water-178/) | Không | Mixkit Free License |
| `pixabay_sparse_bubbles_31611.mp4` | [Pixabay 31611](https://pixabay.com/videos/air-bubbles-underwater-water-31611/) | Không | [Pixabay Content License](https://pixabay.com/service/license-summary/) |
| `pexels_dense_bubbles_7565442.mp4` | [Pexels 7565442](https://www.pexels.com/video/tiny-bubbles-rising-underwater-7565442/) | Không | [Pexels License](https://www.pexels.com/license/) |
| `pixabay_bubbles.mp4` | [Pixabay 342907](https://pixabay.com/videos/bubbles-water-ocean-underwater-342907/) | Không (tải thủ công) | Pixabay Content License |
| `viscache_2P.mp4` (bọt dày qua bó ống) | Zenodo, bản ghi 15479388 | Không (96 MB; tải từ Zenodo) | CC BY 4.0 |

Video của Mixkit/Pixabay/Pexels cho phép dùng miễn phí nhưng **không cho phân phối lại nguyên bản độc lập**, nên không đưa vào repo. Ảnh chụp giao diện trong `docs/images/` có chứa khung hình từ các clip này, chỉ nhằm minh họa phần mềm.

### Bài báo, mã nguồn và bộ dữ liệu đã tham khảo (chỉ đọc, không sao chép mã)

| Nguồn | Dùng để |
|---|---|
| She và cộng sự (2022), đo bọt khí thấm đáy biển bằng camera đôi, [arXiv:2112.07414](https://arxiv.org/abs/2112.07414) | Ý tưởng ellipsoid, đếm theo hàng pixel, lọc contour nhỏ, SORT/Kalman |
| Hart & Conci (2024), VISAPP, bọt giếng ngoài khơi từ video ROV | Ý tưởng kiểm tra fps và mức sai số tham chiếu (*chỉ đọc được phần tóm tắt*) |
| BubbleID (Mask R-CNN + OC-SORT), BubMask (Mask R-CNN) | Tham khảo hướng học sâu; **không dùng** |
| Bộ dữ liệu bọt HZDR (CC BY 4.0, Zenodo/RODARE) | Tham khảo; **không tải** |
| trackpy | So sánh cách theo dõi; không dùng |

Thư viện sử dụng xem bảng [Công nghệ](#công-nghệ-sử-dụng). Danh sách tài liệu đầy đủ ở [LY_THUYET.md, mục 13](LY_THUYET.md#13-tài-liệu-tham-khảo).

## Giới hạn

- **Chưa kiểm chứng với số đo thật.** Các con số lưu lượng trên video mẫu chỉ là minh họa. Cách thiết kế thí nghiệm kiểm chứng nằm ở [LY_THUYET.md, mục 9.3](LY_THUYET.md#93-cách-thiết-kế-thí-nghiệm-kiểm-chứng-nếu-thầy-cô-hỏi-vậy-làm-sao-biết-đúng).
- **Một camera:** thể tích là ước lượng dựa trên giả định đối xứng; không so được với hệ hai camera.
- **Thước phải cùng mặt phẳng** với dòng bọt; khúc xạ qua thành bể/ống và méo ống kính không được hiệu chỉnh. Lệch 10 % khoảng cách làm lệch ~33 % thể tích.
- **Cảnh bọt dày, chồng nhau hoặc rất nhỏ** kém tin cậy (xem bảng kiểm chứng và 3 video mẫu khó).
- Giả định **camera đứng yên** và nền tĩnh có độ tương phản tốt (đèn nền lý tưởng). Camera rung, nền chuyển động, phản chiếu mạnh làm kết quả xấu đi; ống không trong suốt thì không dùng được.
- Ngưỡng phân loại chế độ dòng (bubbly/slug/churn) là luật tay, chỉnh trên dữ liệu tổng hợp.
- Chỉ **quan sát và cảnh báo**, không nối với thiết bị điều khiển. Chưa sẵn sàng triển khai thực địa: cần đánh giá hiệu năng, camera và độ trễ ở môi trường thật.
- Giao diện chạy trên **Windows** (đã thử trên Windows 11); chưa thử hệ khác.

## Lộ trình

- [ ] Dựng thí nghiệm có **lưu lượng kế hoặc bơm thể tích biết trước** để đo sai số thật.
- [ ] Chỉnh bộ phát hiện cho video bọt rất nhỏ/dày (giảm phát hiện nhiễu).
- [ ] Hiệu chỉnh méo ống kính (bàn cờ) và thử hai camera.
- [ ] Thu bộ dữ liệu bọt có nhãn rồi so với YOLOv8-seg trên tập kiểm thử tách theo video.
- [ ] Đo hiệu năng và chạy thử chế độ live dài hạn.
- [ ] Đưa kiểm thử giao diện tự động vào repo kèm CI.
- [ ] Chọn giấy phép cho mã nguồn.

## Khắc phục sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Không thấy video mẫu ở màn hình trống | Chạy `python tai_video_mau.py` hoặc bỏ video vào `examples/` |
| Lưu lượng hiện "—" | Chưa calib hoặc chưa đặt vạch đếm; làm bước 2 và 3 |
| "Chưa có bọt nào qua vạch" | Dời vạch lên đường bọt đi (bước 3) |
| Số liệu có vẻ sai mức độ lớn | Kiểm tra độ dài thước đã nhập (mm, không phải cm) và vật có cùng mặt phẳng với dòng bọt |
| Phân tích lâu | Video dài/độ phân giải cao; app tự thu nhỏ còn 800 px, clip 30–55 s mất khoảng 1–2 phút trên máy phát triển |
| Cảnh báo "video quá chậm" | Bọt dịch hơn một đường kính giữa hai khung; quay fps cao hơn |
| Lỗi mở giao diện | Cài đủ `requirements.txt`; Python phải có Tkinter (bản cài mặc định trên Windows đã có) |
| `settings.json` hỏng | Xóa file; app tạo lại với giá trị mặc định |

## Nhóm thực hiện

| Thành viên | Vai trò |
|---|---|
| **[Tên bạn]** | Camera và thị giác máy tính: phát hiện, theo dõi, đo, tính lưu lượng, giao diện, kiểm thử |
| [Thành viên 2] | [điền] |
| [Thành viên 3] | [điền] |
| [Thành viên 4] | [điền] |

Môn học: **[tên môn]** · Giảng viên: **[tên]** · Học kỳ: **[kỳ]**

## Giấy phép

Chưa chọn giấy phép cho mã nguồn; mặc định bảo lưu mọi quyền cho đến khi nhóm quyết định. Video và dữ liệu của bên thứ ba theo giấy phép riêng ở bảng trên.
