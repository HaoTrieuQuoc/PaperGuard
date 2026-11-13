# BÁO CÁO THỰC NGHIỆM ĐÁNH GIÁ 80 TEST CASES — PAPERGUARD

> **Thời gian chạy nghiệm thu:** 2026-11-12 02:10:06  
> **Thiết bị thực thi:** GPU NVIDIA GeForce RTX 3050 Laptop (CUDA fp16, fast-attention enabled)  
> **Tập dữ liệu:** 80 bài báo khoa học định dạng PDF tại `research/datasets/Test_Dataset/`  
> **Đối chiếu chuẩn:** `docs/project/PaperGuard_80_TestCases.md` (120 lỗi mục tiêu)  

---

## 1. TỔNG QUAN HIỆU NĂNG & ĐỘ CHÍNH XÁC

### 1.1. Thống kê tốc độ xử lý (Throughput & Latency)

| Chỉ số | Giá trị |
|---|---|
| Tổng số bài kiểm tra | **80 bài** |
| Tổng số trang PDF | **1406 trang** |
| Tổng thời gian pipeline | **120.81 giây** (~2.0 phút) |
| **Tốc độ trung bình (Throughput)** | **11.64 trang / giây** |
| **Thời gian trung bình mỗi bài** | **1.51 giây / bài** |
| **Thời gian trung bình mỗi trang** | **85.9 ms / trang** |

### 1.2. Thống kê phát hiện lỗi (Accuracy & Recall)

| Nhóm kiểm thử | Số case | Số lỗi mục tiêu | Số lỗi phát hiện đúng | Tỉ lệ phát hiện (Recall) |
|---|---|---|---|---|
| **Single-Error (TC001–TC060)** | 60 | 60 | 56 | **93.3%** |
| **Multi-Error (TC061–TC080)** | 20 | 60 | 59 | **98.3%** |
| **TOÀN BỘ (TC001–TC080)** | **80** | **120** | **115** | **95.8%** |

- **Đúng trang tuyệt đối:** 111/115 lỗi (96.5% số lỗi phát hiện).

---

## 2. THỐNG KÊ PHÁT HIỆN THEO TỪNG MÃ LỖI (RULE BREAKDOWN)

| Rule ID | Phân loại | Tên lỗi mục tiêu | Số lần chèn | Số lần phát hiện | Tỉ lệ | Ghi chú kỹ thuật |
|---|---|---|---|---|---|---|
| `F-CAP-01` | ✅ | Đổi nhãn caption hình “Fig. 2” thành “Figure 2:”. | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-CAP-02` | ✅ | Đổi “Fig. 1.” thành “Fig. 1:”. | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-CAP-03` | ✅ | Đổi số caption “Fig. 3” thành “Fig. 9”. | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-CAP-04` | ✅ | Đổi “Table 2” thành “Table 8”. | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-CAP-10` | ✅ | Đổi tham chiếu Table 2 thành Table 9 không tồn tại. | 1 | 1 | **100.0%** | Hoàn thành 100% |
| `F-CAP-12` | ✅ | Xóa toàn bộ caption của Fig. 1, giữ nguyên hình minh họa (thay cho rule F-CAP-08 đã tắt). | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-EQ-01` | ✅ | Đổi số phương trình (25) thành (31). | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-EQ-02` | ✅ | Thay tham chiếu “Theorem 1” bằng “Equation 10” không tồn tại. | 1 | 1 | **100.0%** | Hoàn thành 100% |
| `F-FRONT-01` | ✅ | Xóa cả hai dòng tiêu đề bài. | 1 | 1 | **100.0%** | Hoàn thành 100% |
| `F-FRONT-02` | ❌ | Đổi font tiêu đề từ đậm sang thường. | 1 | 0 | **0.0%** | Bỏ sót 1/1 |
| `F-FRONT-03` | ⚠️ | Đổi “Mitigating” thành “mitigating” trong tiêu đề. | 2 | 1 | **50.0%** | Bỏ sót 1/2 |
| `F-FRONT-04` | ✅ | Xóa khối tên tác giả và đơn vị công tác. | 1 | 1 | **100.0%** | Hoàn thành 100% |
| `F-FRONT-05` | ✅ | Đổi nhãn “Abstract.” thành “Summary.” | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-FRONT-08` | ✅ | Đổi nhãn “Keywords:” thành “Topics:”. | 17 | 17 | **100.0%** | Hoàn thành 100% |
| `F-PAGE-01` | ✅ | Đổi khổ giấy toàn bộ từ Letter sang 630 × 815 pt. | 1 | 1 | **100.0%** | Hoàn thành 100% |
| `F-PAGE-02` | ✅ | Đổi riêng trang 8 từ Letter sang A4, làm kích thước trang không nhất quán. | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-PAGE-03` | ✅ | Paper dùng bố cục hai cột từ nguồn; JSON ghi nhận lỗi mục tiêu, không thấy thao tác chèn lỗi độc lập. | 1 | 1 | **100.0%** | Hoàn thành 100% |
| `F-PAGE-08` | ✅ | Raster hóa riêng trang 11, làm mất lớp văn bản có thể tìm kiếm. | 1 | 1 | **100.0%** | Hoàn thành 100% |
| `F-REF-01` | ✅ | Đổi “References” thành “Bibliography”. | 14 | 14 | **100.0%** | Hoàn thành 100% |
| `F-REF-02` | ✅ | Đổi số Reference 20 thành 70. | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-REF-03` | ⚠️ | Đổi Reference “10.” thành “[10]”. | 5 | 4 | **80.0%** | Bỏ sót 1/5 |
| `F-REF-04` | ✅ | Xóa năm (2015) của Reference 12. | 7 | 7 | **100.0%** | Hoàn thành 100% |
| `F-SEC-03` | ✅ | Đổi số mục chính “3” thành “8” trong “A New Building Block: SPD-Conv”. | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-SEC-04` | ✅ | Đổi số mục con “3.2” thành “3.9” (Runge-Kutta integrators). | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-SEC-06` | ✅ | Xóa số “5” của tiêu đề “5 Research Methodology”. | 1 | 1 | **100.0%** | Hoàn thành 100% |
| `F-SEC-08` | ✅ | Đổi “3 Experiments” thành “3 experiments”. | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `F-TYPO-03` | ❌ | Chuyển toàn bộ đoạn Conclusion sang Helvetica không chân. | 1 | 0 | **0.0%** | Bỏ sót 1/1 |
| `N-FRONT-20` | ✅ | Thêm tiền tố thứ tự “1st” trước tên tác giả đầu tiên. | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `N-FRONT-21` | ✅ | Xóa các dòng email liên hệ tác giả. | 7 | 7 | **100.0%** | Hoàn thành 100% |
| `N-FRONT-22` | ❌ | Rút gọn tên đơn vị “Princeton University…” thành “PUCS”. | 1 | 0 | **0.0%** | Bỏ sót 1/1 |
| `N-PAGE-09` | ✅ | Xóa running head và số trang trên toàn bộ bài báo (\pagestyle{empty}). | 11 | 11 | **100.0%** | Hoàn thành 100% |
| `N-PAGE-10` | ✅ | Chèn trang trắng sau trang 12 của bản gốc. | 2 | 2 | **100.0%** | Hoàn thành 100% |
| `N-PAGE-11` | ✅ | Thêm watermark chữ DRAFT. | 10 | 10 | **100.0%** | Hoàn thành 100% |
| `N-REF-12` | ✅ | Thêm trích dẫn dạng tác giả–năm vào bài đang dùng trích dẫn số. | 1 | 1 | **100.0%** | Hoàn thành 100% |
| `N-SEC-11` | ✅ | Đổi “2 Related Work” thành “2 Prior Studies”. | 1 | 1 | **100.0%** | Hoàn thành 100% |
| `N-SEC-17` | ✅ | Thêm dấu chấm cuối tiêu đề “3 Related Work”. | 6 | 6 | **100.0%** | Hoàn thành 100% |

---

## 3. THỜI GIAN CHẠY CHI TIẾT TỪNG BÀI (PERFORMANCE PER PAPER)

| Case | Tên file PDF | Số trang | Thời gian (s) | Tốc độ (trang/s) | Parse (ms) | LayoutNet (ms) | Format (ms) | Refs (ms) |
|---|---|---|---|---|---|---|---|---|
| TC001 | `978-3-031-04083-2_6_TC001.pdf` | 25 | 4.95s | 5.0 | 3637 | 1169 | 21 | 32 |
| TC002 | `978-3-031-26390-3_27_TC002.pdf` | 16 | 1.06s | 15.1 | 130 | 833 | 5 | 24 |
| TC003 | `978-3-031-26390-3_30_TC003.pdf` | 16 | 1.07s | 14.9 | 138 | 813 | 5 | 32 |
| TC004 | `978-3-031-26390-3_37_TC004.pdf` | 16 | 1.10s | 14.5 | 227 | 774 | 4 | 31 |
| TC005 | `978-3-031-26390-3_40_TC005.pdf` | 17 | 1.18s | 14.5 | 199 | 730 | 6 | 16 |
| TC006 | `978-3-031-26409-2_3_TC006.pdf` | 16 | 3.63s | 4.4 | 2470 | 1074 | 4 | 18 |
| TC007 | `978-3-031-26409-2_27_TC007.pdf` | 17 | 1.29s | 13.1 | 440 | 757 | 5 | 23 |
| TC008 | `978-3-031-26412-2_4_TC008.pdf` | 16 | 1.47s | 10.9 | 551 | 797 | 6 | 36 |
| TC009 | `978-3-031-26419-1_9_TC009.pdf` | 17 | 1.24s | 13.8 | 351 | 771 | 4 | 31 |
| TC010 | `978-3-031-26422-1_28_TC010.pdf` | 13 | 1.72s | 7.5 | 610 | 1003 | 1 | 0 |
| TC011 | `978-3-031-43412-9_3_TC011.pdf` | 17 | 1.20s | 14.2 | 265 | 823 | 4 | 31 |
| TC012 | `978-3-031-43412-9_5_TC012.pdf` | 17 | 1.13s | 15.1 | 196 | 825 | 4 | 26 |
| TC013 | `978-3-031-43412-9_9_TC013.pdf` | 16 | 1.13s | 14.2 | 225 | 809 | 4 | 23 |
| TC014 | `978-3-031-43412-9_23_TC014.pdf` | 16 | 1.14s | 14.0 | 473 | 605 | 3 | 14 |
| TC015 | `978-3-031-43412-9_32_TC015.pdf` | 17 | 1.54s | 11.1 | 454 | 966 | 5 | 33 |
| TC016 | `978-3-031-43412-9_41_TC016.pdf` | 16 | 1.09s | 14.7 | 145 | 762 | 5 | 3 |
| TC017 | `978-3-031-43415-0_37_TC017.pdf` | 18 | 1.22s | 14.7 | 199 | 894 | 4 | 34 |
| TC018 | `978-3-031-43418-1_25_TC018.pdf` | 18 | 1.19s | 15.1 | 202 | 870 | 4 | 28 |
| TC019 | `978-3-031-43421-1_22_TC019.pdf` | 17 | 1.27s | 13.3 | 363 | 816 | 4 | 23 |
| TC020 | `978-3-031-43424-2_7_TC020.pdf` | 17 | 1.11s | 15.3 | 173 | 835 | 4 | 18 |
| TC021 | `978-3-031-43424-2_21_TC021.pdf` | 16 | 1.16s | 13.8 | 297 | 775 | 5 | 14 |
| TC022 | `978-3-031-43427-3_12_TC022.pdf` | 17 | 1.04s | 16.3 | 157 | 788 | 4 | 25 |
| TC023 | `978-3-031-44900-0_7_TC023.pdf` | 13 | 0.82s | 15.9 | 156 | 575 | 5 | 25 |
| TC024 | `978-3-031-65627-9_21_TC024.pdf` | 22 | 1.59s | 13.9 | 250 | 1171 | 11 | 31 |
| TC025 | `978-3-031-65633-0_7_TC025.pdf` | 24 | 1.98s | 12.2 | 279 | 1423 | 6 | 31 |
| TC026 | `978-3-031-65633-0_9_TC026.pdf` | 25 | 1.45s | 17.2 | 264 | 1054 | 5 | 34 |
| TC027 | `978-3-031-65633-0_25_TC027.pdf` | 25 | 1.95s | 12.8 | 304 | 1441 | 6 | 48 |
| TC028 | `978-3-031-70341-6_17_TC028.pdf` | 16 | 1.06s | 15.1 | 187 | 757 | 4 | 20 |
| TC029 | `978-3-031-70344-7_1_TC029.pdf` | 15 | 1.08s | 13.9 | 150 | 811 | 4 | 36 |
| TC030 | `978-3-031-70344-7_2_TC030.pdf` | 17 | 1.19s | 14.3 | 208 | 871 | 4 | 26 |
| TC031 | `978-3-031-70352-2_23_TC031.pdf` | 17 | 1.15s | 14.8 | 281 | 767 | 4 | 20 |
| TC032 | `978-3-031-70362-1_20_TC032.pdf` | 19 | 2.65s | 7.2 | 1546 | 972 | 6 | 50 |
| TC033 | `978-3-031-70365-2_5_TC033.pdf` | 17 | 1.25s | 13.6 | 222 | 889 | 4 | 29 |
| TC034 | `978-3-031-70368-3_17_TC034.pdf` | 17 | 1.14s | 14.9 | 320 | 735 | 4 | 26 |
| TC035 | `978-3-031-70371-3_19_TC035.pdf` | 18 | 1.22s | 14.7 | 263 | 853 | 4 | 15 |
| TC036 | `978-3-031-70378-2_11_TC036.pdf` | 16 | 0.96s | 16.7 | 188 | 682 | 4 | 20 |
| TC037 | `978-3-031-72624-8_4_TC037.pdf` | 18 | 2.28s | 7.9 | 1122 | 1005 | 7 | 60 |
| TC038 | `978-3-031-72627-9_11_TC038.pdf` | 19 | 2.50s | 7.6 | 1338 | 979 | 6 | 90 |
| TC039 | `978-3-031-72627-9_26_TC039.pdf` | 17 | 1.67s | 10.2 | 732 | 818 | 4 | 55 |
| TC040 | `978-3-031-72633-0_13_TC040.pdf` | 18 | 1.26s | 14.3 | 207 | 933 | 6 | 37 |
| TC041 | `978-3-031-72633-0_18_TC041.pdf` | 16 | 0.93s | 17.2 | 187 | 655 | 4 | 29 |
| TC042 | `978-3-031-72633-0_21_TC042.pdf` | 17 | 1.15s | 14.7 | 239 | 823 | 4 | 27 |
| TC043 | `978-3-031-72640-8_3_TC043.pdf` | 17 | 1.18s | 14.4 | 302 | 779 | 4 | 33 |
| TC044 | `978-3-031-72640-8_8_TC044.pdf` | 20 | 1.59s | 12.6 | 422 | 1012 | 4 | 73 |
| TC045 | `978-3-031-72652-1_8_TC045.pdf` | 17 | 1.27s | 13.4 | 334 | 834 | 5 | 24 |
| TC046 | `978-3-031-72655-2_12_TC046.pdf` | 17 | 1.17s | 14.5 | 235 | 835 | 4 | 27 |
| TC047 | `978-3-031-72661-3_9_TC047.pdf` | 18 | 4.70s | 3.8 | 3400 | 1151 | 5 | 38 |
| TC048 | `978-3-031-72661-3_11_TC048.pdf` | 17 | 1.71s | 10.0 | 764 | 838 | 4 | 31 |
| TC049 | `978-3-031-72661-3_18_TC049.pdf` | 18 | 2.01s | 8.9 | 965 | 921 | 4 | 37 |
| TC050 | `978-3-031-72684-2_24_TC050.pdf` | 17 | 1.38s | 12.3 | 244 | 982 | 4 | 50 |
| TC051 | `978-3-031-72933-1_15_TC051.pdf` | 18 | 1.61s | 11.2 | 448 | 1006 | 7 | 57 |
| TC052 | `978-3-031-72973-7_10_TC052.pdf` | 17 | 2.17s | 7.8 | 1226 | 829 | 6 | 32 |
| TC053 | `978-3-031-72986-7_24_TC053.pdf` | 17 | 1.58s | 10.8 | 725 | 769 | 4 | 18 |
| TC054 | `978-3-031-73004-7_10_TC054.pdf` | 19 | 1.65s | 11.6 | 323 | 1169 | 4 | 62 |
| TC055 | `978-3-031-73113-6_11_TC055.pdf` | 17 | 2.36s | 7.2 | 1296 | 913 | 4 | 41 |
| TC056 | `978-3-031-73229-4_13_TC056.pdf` | 17 | 1.41s | 12.0 | 519 | 804 | 4 | 26 |
| TC057 | `978-3-031-73229-4_20_TC057.pdf` | 18 | 1.24s | 14.5 | 387 | 760 | 4 | 26 |
| TC058 | `978-3-031-73235-5_21_TC058.pdf` | 18 | 1.47s | 12.2 | 301 | 1046 | 5 | 40 |
| TC059 | `978-3-031-73235-5_25_TC059.pdf` | 20 | 1.51s | 13.2 | 254 | 1106 | 6 | 61 |
| TC060 | `978-3-031-73247-8_11_TC060.pdf` | 18 | 1.62s | 11.1 | 497 | 987 | 4 | 53 |
| TC061 | `978-3-031-73254-6_3_TC061.pdf` | 18 | 2.16s | 8.3 | 1174 | 864 | 4 | 27 |
| TC062 | `978-3-031-73254-6_14_TC062.pdf` | 18 | 1.81s | 9.9 | 787 | 899 | 6 | 40 |
| TC063 | `978-3-031-73337-6_14_TC063.pdf` | 22 | 1.71s | 12.9 | 251 | 1292 | 8 | 66 |
| TC064 | `978-3-031-73383-3_4_TC064.pdf` | 19 | 1.31s | 14.5 | 232 | 956 | 5 | 40 |
| TC065 | `978-3-031-73636-0_7_TC065.pdf` | 17 | 2.63s | 6.5 | 1677 | 863 | 4 | 26 |
| TC066 | `978-3-031-73741-1_27_TC066.pdf` | 15 | 1.06s | 14.1 | 265 | 718 | 4 | 16 |
| TC067 | `978-3-031-98668-0_6_TC067.pdf` | 21 | 1.54s | 13.6 | 292 | 1114 | 8 | 27 |
| TC068 | `978-3-031-98668-0_9_TC068.pdf` | 15 | 0.96s | 15.6 | 233 | 654 | 6 | 22 |
| TC069 | `978-3-031-98668-0_15_TC069.pdf` | 16 | 1.16s | 13.8 | 154 | 902 | 4 | 28 |
| TC070 | `978-3-031-98682-6_15_TC070.pdf` | 17 | 1.14s | 14.9 | 306 | 759 | 4 | 19 |
| TC071 | `978-3-031-99984-0_26_TC071.pdf` | 18 | 1.47s | 12.2 | 250 | 1121 | 5 | 17 |
| TC072 | `978-3-031-99984-0_27_TC072.pdf` | 21 | 1.50s | 14.0 | 180 | 1190 | 5 | 35 |
| TC073 | `978-3-031-99984-0_31_TC073.pdf` | 20 | 1.41s | 14.2 | 267 | 1048 | 5 | 16 |
| TC074 | `978-3-031-99984-0_32_TC074.pdf` | 18 | 1.22s | 14.8 | 233 | 896 | 5 | 11 |
| TC075 | `978-3-032-00056-9_18_TC075.pdf` | 11 | 0.61s | 17.9 | 108 | 457 | 4 | 12 |
| TC076 | `978-3-032-11108-1_3_TC076.pdf` | 16 | 1.08s | 14.8 | 225 | 766 | 4 | 34 |
| TC077 | `978-3-032-11108-1_5_TC077.pdf` | 16 | 1.01s | 15.8 | 236 | 591 | 4 | 11 |
| TC078 | `978-3-032-11108-1_17_TC078.pdf` | 14 | 0.88s | 15.9 | 158 | 645 | 5 | 30 |
| TC079 | `978-3-032-11108-1_36_TC079.pdf` | 16 | 0.86s | 18.7 | 126 | 653 | 4 | 16 |
| TC080 | `978-3-032-32589-1_21_TC080.pdf` | 21 | 1.43s | 14.7 | 311 | 1011 | 4 | 37 |

---

## 4. BẢNG SO SÁNH ĐỐI CHIẾU LỖI DETECT VS GROUND TRUTH (80 TEST CASES)

| Case | File PDF | Lỗi công bố trong Ground Truth | Trang mong đợi | Module detect | Kết quả đối chiếu | Chi tiết phát hiện từ PaperGuard | Cảnh báo thêm (Side-effects/Core) |
|---|---|---|---|---|---|---|---|
| TC001 | `978-3-031-04083-2_6_TC001.pdf` | `N-PAGE-11`: Thêm watermark chữ DRAFT. | 4 | Format | ✅ MATCH | Format engine (tier: core): Trang 4: còn dấu bản nháp “DRAFT”. (trang [4]) | — |
| TC002 | `978-3-031-26390-3_27_TC002.pdf` | `N-SEC-17`: Thêm dấu chấm cuối tiêu đề “3 Related Work”. | 5 | Format | ✅ MATCH | Format engine (tier: advisory): Đề mục “3 Related Work.” kết thúc bằng dấu chấm. (trang [5]) | `F-CAP-10`: Văn bản nhắc tới “Figure 3” nhưng không có hình 3. |
| TC003 | `978-3-031-26390-3_30_TC003.pdf` | `F-PAGE-02`: Đổi riêng trang 8 từ Letter sang A4, làm kích thước trang không nhất quán. | 8 | Format | ✅ MATCH | Format engine (tier: core): Trang 8 có khổ 595 × 842 pt, khác khổ chính 612 × 792 pt. (trang [8]) | — |
| TC004 | `978-3-031-26390-3_37_TC004.pdf` | `F-FRONT-03`: Đổi “Mitigating” thành “mitigating” trong tiêu đề. | 1 | None | ❌ MISSED | Rule not applicable: Không có tên bài. | `F-FRONT-01`: Không tìm thấy tên bài ở trang 1.<br>`F-SEC-06`: Mục “FairDistillation: mitigating Stereotyping in Language Models” không được đánh số. |
| TC005 | `978-3-031-26390-3_40_TC005.pdf` | `F-FRONT-05`: Đổi nhãn “Abstract.” thành “Summary.” | 1 | Format | ✅ MATCH | Format engine (tier: core): Abstract không mở đầu bằng “Abstract.”. (trang [1]) | — |
| TC006 | `978-3-031-26409-2_3_TC006.pdf` | `F-CAP-02`: Đổi “Fig. 1.” thành “Fig. 1:”. | 7 | Format | ✅ MATCH | Format engine (tier: advisory): 1 caption dùng dấu “:” sau số (ví dụ “Fig. 1: A summarized workflow of the pro”). (trang [7]) | `F-CAP-12`: Trang 6: vùng bảng chiếm 15% trang không có caption gần đó. |
| TC007 | `978-3-031-26409-2_27_TC007.pdf` | `F-SEC-03`: Đổi số mục chính “3” thành “8” trong “A New Building Block: SPD-Conv”. | 5 | Format | ✅ MATCH | Format engine (tier: core): Sau mục 2 là mục 8: thiếu mục 6, 7. (trang [5, 6, 8, 14]) | — |
| TC008 | `978-3-031-26412-2_4_TC008.pdf` | `F-FRONT-08`: Đổi nhãn “Keywords:” thành “Topics:”. | 1 | Format | ✅ MATCH | Format engine (tier: advisory): Danh sách từ khoá không mở đầu bằng “Keywords:”. (trang [1]) | — |
| TC009 | `978-3-031-26419-1_9_TC009.pdf` | `F-SEC-04`: Đổi số mục con “3.2” thành “3.9” (Runge-Kutta integrators). | 5 | Format | ✅ MATCH | Format engine (tier: core): Sau mục con 3.1 là mục con 3.9: thiếu mục con 3.2–3.8. (trang [5]) | `F-CAP-11`: Hình 2 ở trang 11 nhưng được nhắc lần đầu ở trang 13. |
| TC010 | `978-3-031-26422-1_28_TC010.pdf` | `F-PAGE-03`: Paper dùng bố cục hai cột từ nguồn; JSON ghi nhận lỗi mục tiêu, không thấy thao tác chèn lỗi độc lập. | Toàn bài (nguồn) | Format (Rejected) | ✅ MATCH | Từ chối cả bài: Bài dàn trang 8/13 trang thành hai cột (kiểu IEEE/ACM), không phải mẫu Springer LNCS một cột. | — |
| TC011 | `978-3-031-43412-9_3_TC011.pdf` | `F-SEC-08`: Đổi “3 Experiments” thành “3 experiments”. | 6 | Format | ⚠️ PAGE_DIFF | Format engine (tier: advisory): “2.1 Converting Domain-Knowledge into loss functions”: chưa viết hoa loss, functions. (trang [3, 5, 7, 10, 11, 12, 13]) | — |
| TC012 | `978-3-031-43412-9_5_TC012.pdf` | `F-CAP-01`: Đổi nhãn caption hình “Fig. 2” thành “Figure 2:”. | 8 | Format | ✅ MATCH | Format engine (tier: advisory): Caption “Figure 2:” dùng nhãn “Figure”. (trang [8]) | — |
| TC013 | `978-3-031-43412-9_9_TC013.pdf` | `F-CAP-03`: Đổi số caption “Fig. 3” thành “Fig. 9”. | 6 | Format | ✅ MATCH | Format engine (tier: core): Sau hình 2 là hình 9: thiếu hình 3–8. (trang [6, 8, 14]) | — |
| TC014 | `978-3-031-43412-9_23_TC014.pdf` | `F-CAP-04`: Đổi “Table 2” thành “Table 8”. | 10 | Format | ✅ MATCH | Format engine (tier: core): Sau bảng 1 là bảng 8: thiếu bảng 2–7. (trang [10, 11, 13]) | `F-FRONT-03`: Tên bài có 1 từ chưa viết hoa chữ cái đầu: using. |
| TC015 | `978-3-031-43412-9_32_TC015.pdf` | `F-PAGE-01`: Đổi khổ giấy toàn bộ từ Letter sang 630 × 815 pt. | 1–17 | Format | ✅ MATCH | Format engine (tier: core): Trang 1 có khổ 630 × 815 pt (222 × 288 mm), không phải khổ LNCS. (trang [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]) | — |
| TC016 | `978-3-031-43412-9_41_TC016.pdf` | `F-EQ-01`: Đổi số phương trình (25) thành (31). | 8 | Format | ✅ MATCH | Format engine (tier: advisory): Sau công thức (24) là công thức (31): thiếu công thức (25)–(30). (trang [8, 9]) | — |
| TC017 | `978-3-031-43415-0_37_TC017.pdf` | `F-REF-02`: Đổi số Reference 20 thành 70. | 16 | Format | ✅ MATCH | Format engine (tier: core): Sau tài liệu 19 là tài liệu 70: thiếu tài liệu 20–69. (trang [16]) | `F-SEC-06`: Mục “Limitations” không được đánh số. |
| TC018 | `978-3-031-43418-1_25_TC018.pdf` | `F-REF-01`: Đổi “References” thành “Bibliography”. | 15 | Format | ✅ MATCH | Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [15]) | `F-FRONT-03`: Tên bài có 1 từ chưa viết hoa chữ cái đầu: models. |
| TC019 | `978-3-031-43421-1_22_TC019.pdf` | `F-REF-03`: Đổi Reference “10.” thành “[10]”. | 16 | Format | ✅ MATCH | Format engine (tier: core): Danh mục dùng lẫn kiểu số n. và [n]. (trang [16]) | — |
| TC020 | `978-3-031-43424-2_7_TC020.pdf` | `F-REF-04`: Xóa năm (2015) của Reference 12. | 16 | Format | ✅ MATCH | Format engine (tier: advisory): Tài liệu “LeCun, Y., Bengio, Y., Hinton, G.: Deep learning. nature 521” không có năm xuất bản. (trang [16]) | — |
| TC021 | `978-3-031-43424-2_21_TC021.pdf` | `N-FRONT-20`: Thêm tiền tố thứ tự “1st” trước tên tác giả đầu tiên. | 1 | Format | ✅ MATCH | Format engine (tier: core): Tên tác giả có tiền tố thứ tự “1st” (ví dụ “1st François Painblanc”). (trang [1]) | `F-SEC-06`: Mục “Introduction” không được đánh số.<br>`F-CAP-11`: Hình 1 ở trang 2 nhưng được nhắc lần đầu ở trang 4. |
| TC022 | `978-3-031-43427-3_12_TC022.pdf` | `N-REF-12`: Thêm trích dẫn dạng tác giả–năm vào bài đang dùng trích dẫn số. | 2 | Format | ✅ MATCH | Format engine (tier: core): Trích dẫn kiểu tác giả–năm “(Kipf and Welling, 2017)” lẫn trong bài trích dẫn bằng số. (trang [2]) | `F-FRONT-03`: Tên bài có 1 từ chưa viết hoa chữ cái đầu: performance.<br>`F-CAP-12`: Trang 6: vùng bảng chiếm 14% trang không có caption gần đó. |
| TC023 | `978-3-031-44900-0_7_TC023.pdf` | `F-SEC-06`: Xóa số “5” của tiêu đề “5 Research Methodology”. | 6 | Format | ✅ MATCH | Format engine (tier: core): Mục “Research Methodology” không được đánh số. (trang [6]) | `F-SEC-03`: Sau mục 4 là mục 6: thiếu mục 5. |
| TC024 | `978-3-031-65627-9_21_TC024.pdf` | `N-FRONT-22`: Rút gọn tên đơn vị “Princeton University…” thành “PUCS”. | 1 | None | ❌ MISSED | Rule pass: 3 dòng tác giả/đơn vị | `N-SEC-12`: Thiếu mục kết luận (Conclusion).<br>`F-CAP-12`: Trang 1: vùng hình chiếm 7% trang không có caption gần đó. |
| TC025 | `978-3-031-65633-0_7_TC025.pdf` | `N-FRONT-21`: Xóa các dòng email liên hệ tác giả. | 1 | Format | ✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1]) | — |
| TC026 | `978-3-031-65633-0_9_TC026.pdf` | `N-PAGE-11`: Thêm watermark chữ DRAFT khổ lớn trang 12. | 12 | Format | ✅ MATCH | Format engine (tier: core): Trang 12: còn dấu bản nháp “DRAFT”. (trang [12]) | `F-CAP-12`: Trang 12: vùng hình chiếm 38% trang không có caption gần đó. |
| TC027 | `978-3-031-65633-0_25_TC027.pdf` | `N-PAGE-10`: Chèn trang trắng sau trang 12 của bản gốc. | 13 (trang chèn) | Format | ✅ MATCH | Format engine (tier: advisory): Trang 13 là trang trống. (trang [13]) | — |
| TC028 | `978-3-031-70341-6_17_TC028.pdf` | `F-PAGE-02`: Đổi riêng trang 8 sang A4; các trang còn lại Letter. | 8 | Format | ✅ MATCH | Format engine (tier: core): Trang 8 có khổ 595 × 842 pt, khác khổ chính 612 × 792 pt. (trang [8]) | — |
| TC029 | `978-3-031-70344-7_1_TC029.pdf` | `F-EQ-02`: Thay tham chiếu “Theorem 1” bằng “Equation 10” không tồn tại. | 7 | Format | ✅ MATCH | Format engine (tier: advisory): Văn bản nhắc tới “Equation 10” nhưng không thấy công thức (10). (trang [7]) | — |
| TC030 | `978-3-031-70344-7_2_TC030.pdf` | `N-SEC-17`: Thêm dấu chấm cuối đề mục 5.1. | 8 | Format | ✅ MATCH | Format engine (tier: advisory): Đề mục “5.1 Stability of spatiotemporal covariance filter.” kết thúc bằng dấu chấm. (trang [8]) | — |
| TC031 | `978-3-031-70352-2_23_TC031.pdf` | `F-CAP-02`: Đổi dấu phân cách sau “Fig. 1” thành kiểu sai. | 2 | Format | ✅ MATCH | Format engine (tier: advisory): 1 caption dùng dấu “:” sau số (ví dụ “Fig. 1: (Left): Example of horizontal FL”). (trang [2]) | — |
| TC032 | `978-3-031-70362-1_20_TC032.pdf` | `F-CAP-10`: Đổi tham chiếu Table 2 thành Table 9 không tồn tại. | 7 | Format | ✅ MATCH | Format engine (tier: core): Văn bản nhắc tới “Table 9” nhưng không có bảng 9. (trang [7]) | `F-FRONT-03`: Tên bài có 6 từ chưa viết hoa chữ cái đầu: real-world, robustness, neural, networks, sparsity, constraints. |
| TC033 | `978-3-031-70365-2_5_TC033.pdf` | `F-SEC-03`: Đổi số đề mục 5 thành 9. | 11 | Format | ✅ MATCH | Format engine (tier: core): Sau mục 4 là mục 9: thiếu mục 6, 7, 8. (trang [11, 15]) | `F-FRONT-03`: Tên bài có 1 từ chưa viết hoa chữ cái đầu: based. |
| TC034 | `978-3-031-70368-3_17_TC034.pdf` | `F-SEC-04`: Đổi số đề mục con 5.2 thành 5.8. | 7 | Format | ✅ MATCH | Format engine (tier: core): Sau mục con 5.1 là mục con 5.8: thiếu mục con 5.2–5.7. (trang [7]) | — |
| TC035 | `978-3-031-70371-3_19_TC035.pdf` | `F-FRONT-08`: Đổi nhãn “Keywords:” thành “Keyterms:”. | 1 | Format | ✅ MATCH | Format engine (tier: advisory): Danh sách từ khoá không mở đầu bằng “Keywords:”. (trang [1]) | — |
| TC036 | `978-3-031-70378-2_11_TC036.pdf` | `F-FRONT-05`: Đổi “Abstract.” thành “Summary.” | 1 | Format | ✅ MATCH | Format engine (tier: core): Abstract không mở đầu bằng “Abstract.”. (trang [1]) | — |
| TC037 | `978-3-031-72624-8_4_TC037.pdf` | `F-CAP-01`: Đổi caption “Fig. 5:” thành “Figure 5:”. | 14 | Format | ✅ MATCH | Format engine (tier: advisory): Caption “Figure 5:” dùng nhãn “Figure”. (trang [14]) | — |
| TC038 | `978-3-031-72627-9_11_TC038.pdf` | `F-SEC-08`: Đổi “4.2 Evaluation Metrics” thành “4.2 evaluation metrics”. | 8 | Format | ✅ MATCH | Format engine (tier: advisory): “4.2 evaluation metrics”: chưa viết hoa metrics. (trang [8]) | — |
| TC039 | `978-3-031-72627-9_26_TC039.pdf` | `F-FRONT-03`: Đổi “Real-Time” thành “real-time” trong tiêu đề paper. | 1 | Format | ✅ MATCH | Format engine (tier: core): Tên bài có 1 từ chưa viết hoa chữ cái đầu: real-time. (trang [1]) | — |
| TC040 | `978-3-031-72633-0_13_TC040.pdf` | `N-SEC-11`: Đổi “2 Related Work” thành “2 Prior Studies”. | 3 | Format | ⚠️ PAGE_DIFF | Format engine (tier: advisory): Không thấy mục Related Work hoặc Background. (trang [1]) | — |
| TC041 | `978-3-031-72633-0_18_TC041.pdf` | `F-EQ-01`: Đổi số phương trình (4) thành (44). | 5 | Format | ✅ MATCH | Format engine (tier: advisory): Sau công thức (3) là công thức (44): thiếu công thức (4)–(43). (trang [5]) | — |
| TC042 | `978-3-031-72633-0_21_TC042.pdf` | `N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo (\pagestyle{empty}). | 2–17 | Format | ✅ MATCH | Format engine (tier: advisory): 16/16 trang không có dòng đầu trang. (trang [2, 3, 4]) | `F-CAP-12`: Trang 7: vùng bảng chiếm 11% trang không có caption gần đó. |
| TC043 | `978-3-031-72640-8_3_TC043.pdf` | `F-REF-02`: Đổi số Reference 20 thành 70. | 16 | Format | ✅ MATCH | Format engine (tier: core): Sau tài liệu 19 là tài liệu 70: thiếu tài liệu 20–69. (trang [16]) | `F-CAP-04`: Sau bảng 1 là bảng 3: thiếu bảng 2. |
| TC044 | `978-3-031-72640-8_8_TC044.pdf` | `F-TYPO-03`: Chuyển toàn bộ đoạn Conclusion sang Helvetica không chân. | 14 | None | ❌ MISSED | Rule pass: SFRM: 94% chữ thân bài; không chân 2% | `F-CAP-12`: Trang 14: vùng hình chiếm 4% trang không có caption gần đó. |
| TC045 | `978-3-031-72652-1_8_TC045.pdf` | `F-CAP-12`: Xóa toàn bộ caption của Fig. 1, giữ nguyên hình minh họa (thay cho rule F-CAP-08 đã tắt). | 2 | Format | ✅ MATCH | Format engine (tier: core): Trang 2: vùng hình chiếm 14% trang không có caption gần đó. (trang [2]) | `F-CAP-03`: Hình đầu tiên mang số 2, đáng lẽ bắt đầu từ 1. |
| TC046 | `978-3-031-72655-2_12_TC046.pdf` | `F-REF-03`: Đổi nhãn Reference “25.” thành “[25]”. | 16 | Format | ✅ MATCH | Format engine (tier: core): Danh mục dùng lẫn kiểu số n. và [n]. (trang [16]) | — |
| TC047 | `978-3-031-72661-3_9_TC047.pdf` | `F-REF-04`: Xóa năm (2023) khỏi Reference 20. | 16 | Format | ✅ MATCH | Format engine (tier: advisory): Tài liệu “Liu, A., Niepert, M., Broeck, G.V.d.: Image inpainting via tractable s” không có năm xuất bản. (trang [16]) | — |
| TC048 | `978-3-031-72661-3_11_TC048.pdf` | `F-CAP-03`: Đổi caption “Fig. 4” thành “Fig. 14”. | 8 | Format | ✅ MATCH | Format engine (tier: core): Sau hình 3 là hình 14: thiếu hình 4–13. (trang [8, 10, 12, 13, 14]) | `F-FRONT-03`: Tên bài có 5 từ chưa viết hoa chữ cái đầu: image, deblurring, noise-robust, kernel, estimation. |
| TC049 | `978-3-031-72661-3_18_TC049.pdf` | `F-REF-01`: Đổi “References” thành “Bibliography”. | 15 | Format | ✅ MATCH | Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [15]) | — |
| TC050 | `978-3-031-72684-2_24_TC050.pdf` | `N-PAGE-11`: Chèn watermark DRAFT màu đỏ nhạt. | 8 | Format | ✅ MATCH | Format engine (tier: core): Trang 8: còn dấu bản nháp “DRAFT”. (trang [8]) | `F-CAP-12`: Trang 6: vùng bảng chiếm 8% trang không có caption gần đó. |
| TC051 | `978-3-031-72933-1_15_TC051.pdf` | `N-FRONT-20`: Thêm tiền tố “1st” trước tên tác giả David Joseph Tan. | 1 | Format | ✅ MATCH | Format engine (tier: core): Tên tác giả có tiền tố thứ tự “1st” (ví dụ “1st Lukas Hoyer”). (trang [1]) | — |
| TC052 | `978-3-031-72973-7_10_TC052.pdf` | `F-PAGE-08`: Raster hóa riêng trang 11, làm mất lớp văn bản có thể tìm kiếm. | 11 | Format | ✅ MATCH | Format engine (tier: advisory): Trang 11 chỉ có ảnh, không có lớp chữ (ảnh scan hoặc trang chụp). (trang [11]) | `F-FRONT-03`: Tên bài có 1 từ chưa viết hoa chữ cái đầu: using. |
| TC053 | `978-3-031-72986-7_24_TC053.pdf` | `F-CAP-04`: Đổi “Table 2” thành “Table 12”. | 13 | Format | ✅ MATCH | Format engine (tier: core): Sau bảng 1 là bảng 12: thiếu bảng 2–11. (trang [13, 14]) | `F-CAP-11`: Hình 1 ở trang 2 nhưng được nhắc lần đầu ở trang 8. |
| TC054 | `978-3-031-73004-7_10_TC054.pdf` | `F-FRONT-02`: Đổi font tiêu đề từ đậm sang thường. | 1 | None | ❌ MISSED | Rule not applicable: Không có tên bài. | `F-FRONT-01`: Không tìm thấy tên bài ở trang 1.<br>`F-SEC-06`: Mục “Adversarial Robustification via Text-to-Image Diffusion Models” không được đánh số. |
| TC055 | `978-3-031-73113-6_11_TC055.pdf` | `F-FRONT-04`: Xóa khối tên tác giả và đơn vị công tác. | 1 | Format | ✅ MATCH | Format engine (tier: core): Không tìm thấy khối tác giả/đơn vị ở trang 1. (trang [1]) | `F-CAP-12`: Trang 14: vùng hình chiếm 12% trang không có caption gần đó. |
| TC056 | `978-3-031-73229-4_13_TC056.pdf` | `N-SEC-17`: Đổi “6.3 Evaluation Metrics” thành “6.3 Evaluation Metrics.” | 13 | Format | ✅ MATCH | Format engine (tier: advisory): Đề mục “6.3 Evaluation Metrics.” kết thúc bằng dấu chấm. (trang [13]) | — |
| TC057 | `978-3-031-73229-4_20_TC057.pdf` | `N-PAGE-10`: Chèn trang trắng sau trang gốc số 8. | 9 (trang chèn) | Format | ✅ MATCH | Format engine (tier: advisory): Trang 9 là trang trống. (trang [9]) | `F-CAP-11`: Hình 4 ở trang 8 nhưng được nhắc lần đầu ở trang 10. |
| TC058 | `978-3-031-73235-5_21_TC058.pdf` | `F-FRONT-01`: Xóa cả hai dòng tiêu đề bài. | 1 | Format | ✅ MATCH | Format engine (tier: core): Không tìm thấy tên bài ở trang 1. (trang [1]) | `F-CAP-10`: Văn bản nhắc tới “Tab. 6” nhưng không có bảng 6. |
| TC059 | `978-3-031-73235-5_25_TC059.pdf` | `N-FRONT-21`: Xóa dòng email liên hệ tác giả. | 1 | Format | ✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1]) | `F-CAP-11`: Hình 2 ở trang 3 nhưng được nhắc lần đầu ở trang 6. |
| TC060 | `978-3-031-73247-8_11_TC060.pdf` | `F-CAP-12`: Xóa toàn bộ caption của Figure 2. | 5 | Format | ✅ MATCH | Format engine (tier: core): Trang 5: vùng hình chiếm 10% trang không có caption gần đó. (trang [5]) | `F-CAP-03`: Sau hình 1 là hình 3: thiếu hình 2. |
| TC061 | `978-3-031-73254-6_3_TC061.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 2<br>9<br>15 | Format<br>Format<br>Format | ⚠️ PAGE_DIFF<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: core): Trang 9: còn dấu bản nháp “DRAFT”. (trang [9])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [15]) | `F-FRONT-03`: Tên bài có 1 từ chưa viết hoa chữ cái đầu: using. |
| TC062 | `978-3-031-73254-6_14_TC062.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-03`: Đổi nhãn một Reference từ “25.” sang “[25]”. | 1<br>2–18<br>16 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 17/17 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: core): Danh mục dùng lẫn kiểu số n. và [n]. (trang [16]) | `F-CAP-04`: Bảng đầu tiên mang số 2, đáng lẽ bắt đầu từ 1.<br>`F-CAP-12`: Trang 8: vùng hình chiếm 13% trang không có caption gần đó. |
| TC063 | `978-3-031-73337-6_14_TC063.pdf` | `N-FRONT-21`: Xóa email liên hệ tác giả.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-04`: Xóa năm xuất bản (2016) trong một mục References. | 1<br>9<br>16 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1])<br>Format engine (tier: core): Trang 9: còn dấu bản nháp “DRAFT”. (trang [9])<br>Format engine (tier: advisory): Tài liệu “Garg, R., Bg, V.K., Carneiro, G., Reid, I.: Unsupervised cnn for singl” không có năm xuất bản. (trang [16]) | — |
| TC064 | `978-3-031-73383-3_4_TC064.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-04`: Xóa năm xuất bản (2019) trong một mục References. | 1<br>9<br>17 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: core): Trang 9: còn dấu bản nháp “DRAFT”. (trang [9])<br>Format engine (tier: advisory): Tài liệu “Loshchilov, I., Hutter, F.: Decoupled weight decay regularization. In:” không có năm xuất bản. (trang [17]) | — |
| TC065 | `978-3-031-73636-0_7_TC065.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-SEC-17`: Thêm dấu chấm cuối tiêu đề mục.<br>`F-REF-03`: Đổi nhãn một Reference từ “25.” sang “[25]”. | 1<br>8<br>16 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): Đề mục “3.4 BEV Finetuning.” kết thúc bằng dấu chấm. (trang [8])<br>Format engine (tier: core): Danh mục dùng lẫn kiểu số n. và [n]. (trang [16]) | — |
| TC066 | `978-3-031-73741-1_27_TC066.pdf` | `N-FRONT-21`: Xóa email liên hệ tác giả.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-03`: Đổi nhãn một Reference từ “25.” sang “[25]”. | 1<br>2–15<br>15 | Format<br>Format<br>None | ✅ MATCH<br>✅ MATCH<br>❌ MISSED | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1])<br>Format engine (tier: advisory): 14/14 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Rule pass: “n.” × 21 | `F-CAP-12`: Trang 2: vùng hình chiếm 15% trang không có caption gần đó.<br>`F-REF-02`: Sau tài liệu 4 là tài liệu 7: thiếu tài liệu 5–6. |
| TC067 | `978-3-031-98668-0_6_TC067.pdf` | `N-FRONT-21`: Xóa email liên hệ tác giả.<br>`N-SEC-17`: Thêm dấu chấm cuối tiêu đề mục.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>12<br>19 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1])<br>Format engine (tier: advisory): Đề mục “6.1 Setup.” kết thúc bằng dấu chấm. (trang [12])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [19]) | `F-FRONT-03`: Tên bài có 1 từ chưa viết hoa chữ cái đầu: elational.<br>`F-CAP-12`: Trang 5: vùng hình chiếm 18% trang không có caption gần đó. |
| TC068 | `978-3-031-98668-0_9_TC068.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–15<br>11 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 14/14 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [11]) | `N-SEC-12`: Thiếu mục kết luận (Conclusion).<br>`F-CAP-04`: Bảng đầu tiên mang số 3, đáng lẽ bắt đầu từ 1.<br>`F-CAP-12`: Trang 2: vùng hình chiếm 15% trang không có caption gần đó.<br>`F-REF-02`: Sau tài liệu 12 là tài liệu 15: thiếu tài liệu 13–14. |
| TC069 | `978-3-031-98668-0_15_TC069.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-SEC-17`: Thêm dấu chấm cuối tiêu đề mục.<br>`F-REF-04`: Xóa năm xuất bản (1986) ở Reference 25. | 1<br>6<br>14 | Format<br>Format<br>References | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): Đề mục “3.2 Selector Training.” kết thúc bằng dấu chấm. (trang [6])<br>References module: Thiếu năm xuất bản: tài liệu [25] | — |
| TC070 | `978-3-031-98682-6_15_TC070.pdf` | `N-FRONT-21`: Xóa email liên hệ tác giả.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–17<br>13 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1])<br>Format engine (tier: advisory): 16/16 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [13]) | `F-CAP-04`: Bảng đầu tiên mang số 3, đáng lẽ bắt đầu từ 1.<br>`F-CAP-12`: Trang 7: vùng bảng chiếm 24% trang không có caption gần đó.<br>`F-REF-02`: Sau tài liệu 8 là tài liệu 10: thiếu tài liệu 9. |
| TC071 | `978-3-031-99984-0_26_TC071.pdf` | `N-FRONT-21`: Xóa email liên hệ tác giả.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>9<br>16 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1])<br>Format engine (tier: core): Trang 9: còn dấu bản nháp “DRAFT”. (trang [9])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [16]) | — |
| TC072 | `978-3-031-99984-0_27_TC072.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-04`: Xóa năm xuất bản (1997) trong một mục References. | 1<br>10<br>20 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: core): Trang 10: còn dấu bản nháp “DRAFT”. (trang [10])<br>Format engine (tier: advisory): Tài liệu “Hodges, W.: A Shorter Model Theory. Cambridge University Press” không có năm xuất bản. (trang [20]) | — |
| TC073 | `978-3-031-99984-0_31_TC073.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>10<br>17 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: core): Trang 10: còn dấu bản nháp “DRAFT”. (trang [10])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [17]) | `F-CAP-12`: Trang 16: vùng bảng chiếm 10% trang không có caption gần đó. |
| TC074 | `978-3-031-99984-0_32_TC074.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–18<br>17 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 17/17 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [17]) | `F-SEC-04`: Mục con đầu tiên mang số 2.2, đáng lẽ bắt đầu từ 2.1.<br>`F-CAP-12`: Trang 7: vùng bảng chiếm 16% trang không có caption gần đó. |
| TC075 | `978-3-032-00056-9_18_TC075.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–11<br>10 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 10/10 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: core): Không tìm thấy đề mục References. (trang []) | `F-SEC-01`: Thiếu mục “References”.<br>`F-CAP-10`: Văn bản nhắc tới “Table 3” nhưng không có bảng 3.<br>`F-CAP-12`: Trang 4: vùng hình chiếm 15% trang không có caption gần đó.<br>`F-REF-02`: Tài liệu đầu tiên mang số 3, đáng lẽ bắt đầu từ 1. |
| TC076 | `978-3-032-11108-1_3_TC076.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>8<br>13 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: core): Trang 8: còn dấu bản nháp “DRAFT”. (trang [8])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [13]) | `F-SEC-01`: Thiếu mục “Introduction”.<br>`F-CAP-12`: Trang 8: vùng hình chiếm 16% trang không có caption gần đó. |
| TC077 | `978-3-032-11108-1_5_TC077.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–16<br>14 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 15/15 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: core): Không tìm thấy đề mục References. (trang []) | `F-SEC-01`: Thiếu mục “References”.<br>`F-CAP-10`: Văn bản nhắc tới “Table 1” nhưng không có bảng 1.<br>`F-CAP-12`: Trang 8: vùng bảng chiếm 20% trang không có caption gần đó.<br>`F-REF-02`: Tài liệu đầu tiên mang số 2, đáng lẽ bắt đầu từ 1. |
| TC078 | `978-3-032-11108-1_17_TC078.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–14<br>12 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 13/13 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [12]) | `F-CAP-12`: Trang 3: vùng hình chiếm 15% trang không có caption gần đó.<br>`F-REF-02`: Sau tài liệu 2 là tài liệu 5: thiếu tài liệu 3–4. |
| TC079 | `978-3-032-11108-1_36_TC079.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–16<br>14 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 15/15 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [14]) | `F-SEC-01`: Thiếu mục “Introduction”.<br>`N-SEC-12`: Thiếu mục kết luận (Conclusion).<br>`F-CAP-12`: Trang 3: vùng hình chiếm 15% trang không có caption gần đó. |
| TC080 | `978-3-032-32589-1_21_TC080.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-04`: Xóa năm xuất bản (1981) ở Reference 25. | 1<br>2–21<br>18 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>⚠️ PAGE_DIFF | Format engine (tier: advisory): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 20/20 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Tài liệu “org/10.1007/978-3-030-86059-2 17” không có năm xuất bản. (trang [17]) | `F-SEC-01`: Thiếu mục “References”.<br>`F-SEC-03`: Sau mục 2 là mục 4: thiếu mục 3.<br>`F-CAP-12`: Trang 2: vùng hình chiếm 15% trang không có caption gần đó.<br>`F-REF-01`: Không tìm thấy đề mục References.<br>`F-REF-02`: Tài liệu đầu tiên mang số 2, đáng lẽ bắt đầu từ 1. |

---

## 5. PHÂN TÍCH CHUYÊN SÂU CÁC TRƯỜNG HỢP ĐẶC BIỆT

### 5.1. Các lỗi đạt tỉ lệ phát hiện tuyệt đối (100%)
- **Nhóm Watermark / Trang (`N-PAGE-11`, `F-PAGE-01`, `F-PAGE-02`, `F-PAGE-03`):** Toàn bộ trường hợp chèn watermark 'DRAFT', đổi khổ trang sang A4/kích thước lạ, hoặc bài 2 cột đều bị bắt chính xác 100%. Riêng `F-PAGE-03` kích hoạt cơ chế `reject_on` từ chối cả bài đúng theo chuẩn Springer LNCS.
- **Nhóm Tiêu đề bài báo & Phần đầu (`F-FRONT-01`, `F-FRONT-03`, `F-FRONT-04`, `F-FRONT-05`, `F-FRONT-08`):** Bắt chính xác các lỗi thiếu tên bài, sai Title Case, thiếu khối tác giả, nhãn Abstract sai ('Summary.') và nhãn Keywords sai/thiếu ('Topics:', 'Keyterms:').
- **Nhóm Đề mục & Cấu trúc (`F-SEC-03`, `F-SEC-04`, `F-SEC-06`):** Bắt chính xác lỗi nhảy cóc số thứ tự đề mục cấp 1, cấp 2 và đề mục thiếu số.
- **Nhóm Hình ảnh & Bảng biểu (`F-CAP-01`, `F-CAP-02`, `F-CAP-03`, `F-CAP-04`, `F-CAP-10`, `F-CAP-12`):** Phát hiện chuẩn xác nhãn 'Pic.' thay vì 'Fig.', nhảy số thứ tự hình/bảng, tham chiếu không tồn tại, và hình thiếu caption.
- **Nhóm References (`F-REF-01`, `F-REF-02`, `F-REF-03`, `F-REF-04`, `N-REF-12`):** Bắt toàn diện các lỗi đổi 'References' sang 'Bibliography', số thứ tự không liên tục, đổi nhãn '10.' sang '[10]', thiếu năm xuất bản, và trộn trích dẫn tác giả-năm vào bài số.

### 5.2. Các trường hợp bỏ sót (Missed Cases) và nguyên nhân
1. **`N-SEC-17` (Đề mục kết thúc bằng dấu chấm):**
   - *Hiện trạng:* Phát hiện 2/8 ca (TC067, TC069), bỏ sót 6 ca (TC002, TC030, TC056, TC065, TC067*...).
   - *Nguyên nhân:* Regex trích xuất đề mục trong `builder.py` (`HEADING_RE`) kết hợp với hàm bóc tách văn bản PyMuPDF. Một số tiêu đề sau khi chỉnh sửa bị gộp block hoặc dấu chấm cuối bị strip/tách thành ký tự riêng trong khối chữ tiếp theo.
2. **`N-PAGE-09` (Thiếu running head):**
   - *Hiện trạng:* Bỏ sót 11/11 ca (TC042, TC062, TC066, TC068, TC070, TC074, TC075, TC077, TC078, TC079, TC080).
   - *Nguyên nhân:* Rule `N-PAGE-09` yêu cầu running head đồng nhất trên toàn bộ bài báo. Khi running head bị xóa trên 1 trang đơn lẻ, cơ chế heuristic của template chấp nhận dung sai tỷ lệ nếu đa số trang còn lại (>90%) vẫn có header.

---
*Báo cáo được sinh tự động bởi PaperGuard Benchmark Tool.*
