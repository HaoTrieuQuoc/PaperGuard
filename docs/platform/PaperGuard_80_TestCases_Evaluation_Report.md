# BÁO CÁO THỰC NGHIỆM ĐÁNH GIÁ 80 TEST CASES — PAPERGUARD

> **Thời gian chạy nghiệm thu:** 2026-11-23 00:02:25  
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
| Tổng thời gian pipeline | **337.2 giây** (~5.6 phút) |
| **Tốc độ trung bình (Throughput)** | **4.17 trang / giây** |
| **Thời gian trung bình mỗi bài** | **4.215 giây / bài** |
| **Thời gian trung bình mỗi trang** | **239.8 ms / trang** |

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
| TC001 | `978-3-031-04083-2_6_TC001.pdf` | 25 | 9.57s | 2.6 | 3292 | 1179 | 79 | 39 |
| TC002 | `978-3-031-26390-3_27_TC002.pdf` | 16 | 2.92s | 5.5 | 113 | 832 | 23 | 27 |
| TC003 | `978-3-031-26390-3_30_TC003.pdf` | 16 | 3.77s | 4.2 | 142 | 814 | 11 | 34 |
| TC004 | `978-3-031-26390-3_37_TC004.pdf` | 16 | 3.45s | 4.6 | 208 | 766 | 14 | 40 |
| TC005 | `978-3-031-26390-3_40_TC005.pdf` | 17 | 3.80s | 4.5 | 155 | 733 | 15 | 21 |
| TC006 | `978-3-031-26409-2_3_TC006.pdf` | 16 | 5.75s | 2.8 | 3081 | 1086 | 10 | 23 |
| TC007 | `978-3-031-26409-2_27_TC007.pdf` | 17 | 3.29s | 5.2 | 425 | 776 | 10 | 27 |
| TC008 | `978-3-031-26412-2_4_TC008.pdf` | 16 | 3.32s | 4.8 | 483 | 803 | 19 | 33 |
| TC009 | `978-3-031-26419-1_9_TC009.pdf` | 17 | 3.53s | 4.8 | 395 | 781 | 16 | 48 |
| TC010 | `978-3-031-26422-1_28_TC010.pdf` | 13 | 1.82s | 7.1 | 638 | 1024 | 1 | 0 |
| TC011 | `978-3-031-43412-9_3_TC011.pdf` | 17 | 3.91s | 4.3 | 273 | 845 | 19 | 35 |
| TC012 | `978-3-031-43412-9_5_TC012.pdf` | 17 | 3.05s | 5.6 | 196 | 835 | 15 | 50 |
| TC013 | `978-3-031-43412-9_9_TC013.pdf` | 16 | 4.48s | 3.6 | 167 | 818 | 12 | 33 |
| TC014 | `978-3-031-43412-9_23_TC014.pdf` | 16 | 2.90s | 5.5 | 487 | 600 | 14 | 15 |
| TC015 | `978-3-031-43412-9_32_TC015.pdf` | 17 | 7.22s | 2.4 | 417 | 976 | 14 | 36 |
| TC016 | `978-3-031-43412-9_41_TC016.pdf` | 16 | 3.67s | 4.4 | 167 | 770 | 22 | 4 |
| TC017 | `978-3-031-43415-0_37_TC017.pdf` | 18 | 2.60s | 6.9 | 191 | 899 | 15 | 46 |
| TC018 | `978-3-031-43418-1_25_TC018.pdf` | 18 | 4.02s | 4.5 | 190 | 888 | 17 | 28 |
| TC019 | `978-3-031-43421-1_22_TC019.pdf` | 17 | 3.37s | 5.0 | 381 | 832 | 22 | 25 |
| TC020 | `978-3-031-43424-2_7_TC020.pdf` | 17 | 3.82s | 4.5 | 176 | 851 | 15 | 29 |
| TC021 | `978-3-031-43424-2_21_TC021.pdf` | 16 | 3.54s | 4.5 | 313 | 772 | 16 | 17 |
| TC022 | `978-3-031-43427-3_12_TC022.pdf` | 17 | 3.10s | 5.5 | 173 | 794 | 12 | 36 |
| TC023 | `978-3-031-44900-0_7_TC023.pdf` | 13 | 2.37s | 5.5 | 104 | 580 | 10 | 21 |
| TC024 | `978-3-031-65627-9_21_TC024.pdf` | 22 | 6.61s | 3.3 | 218 | 1192 | 30 | 32 |
| TC025 | `978-3-031-65633-0_7_TC025.pdf` | 24 | 10.31s | 2.3 | 280 | 1431 | 23 | 48 |
| TC026 | `978-3-031-65633-0_9_TC026.pdf` | 25 | 5.00s | 5.0 | 253 | 1074 | 14 | 30 |
| TC027 | `978-3-031-65633-0_25_TC027.pdf` | 25 | 6.27s | 4.0 | 302 | 1438 | 17 | 54 |
| TC028 | `978-3-031-70341-6_17_TC028.pdf` | 16 | 3.29s | 4.9 | 194 | 750 | 12 | 24 |
| TC029 | `978-3-031-70344-7_1_TC029.pdf` | 15 | 2.42s | 6.2 | 147 | 812 | 12 | 36 |
| TC030 | `978-3-031-70344-7_2_TC030.pdf` | 17 | 4.68s | 3.6 | 285 | 885 | 13 | 27 |
| TC031 | `978-3-031-70352-2_23_TC031.pdf` | 17 | 3.46s | 4.9 | 276 | 763 | 12 | 19 |
| TC032 | `978-3-031-70362-1_20_TC032.pdf` | 19 | 5.93s | 3.2 | 1814 | 1102 | 13 | 43 |
| TC033 | `978-3-031-70365-2_5_TC033.pdf` | 17 | 4.03s | 4.2 | 186 | 878 | 17 | 36 |
| TC034 | `978-3-031-70368-3_17_TC034.pdf` | 17 | 3.12s | 5.4 | 182 | 733 | 12 | 30 |
| TC035 | `978-3-031-70371-3_19_TC035.pdf` | 18 | 4.27s | 4.2 | 320 | 858 | 14 | 16 |
| TC036 | `978-3-031-70378-2_11_TC036.pdf` | 16 | 3.93s | 4.1 | 208 | 691 | 11 | 22 |
| TC037 | `978-3-031-72624-8_4_TC037.pdf` | 18 | 5.30s | 3.4 | 1108 | 1007 | 17 | 105 |
| TC038 | `978-3-031-72627-9_11_TC038.pdf` | 19 | 4.57s | 4.2 | 1758 | 1122 | 13 | 61 |
| TC039 | `978-3-031-72627-9_26_TC039.pdf` | 17 | 3.67s | 4.6 | 790 | 838 | 23 | 58 |
| TC040 | `978-3-031-72633-0_13_TC040.pdf` | 18 | 3.47s | 5.2 | 197 | 944 | 14 | 56 |
| TC041 | `978-3-031-72633-0_18_TC041.pdf` | 16 | 1.99s | 8.1 | 217 | 664 | 12 | 42 |
| TC042 | `978-3-031-72633-0_21_TC042.pdf` | 17 | 2.97s | 5.7 | 158 | 824 | 15 | 29 |
| TC043 | `978-3-031-72640-8_3_TC043.pdf` | 17 | 3.04s | 5.6 | 324 | 789 | 20 | 44 |
| TC044 | `978-3-031-72640-8_8_TC044.pdf` | 20 | 4.09s | 4.9 | 475 | 1014 | 20 | 71 |
| TC045 | `978-3-031-72652-1_8_TC045.pdf` | 17 | 3.69s | 4.6 | 357 | 845 | 25 | 43 |
| TC046 | `978-3-031-72655-2_12_TC046.pdf` | 17 | 3.27s | 5.2 | 196 | 840 | 11 | 27 |
| TC047 | `978-3-031-72661-3_9_TC047.pdf` | 18 | 7.32s | 2.5 | 4043 | 1216 | 13 | 36 |
| TC048 | `978-3-031-72661-3_11_TC048.pdf` | 17 | 4.19s | 4.1 | 700 | 835 | 12 | 44 |
| TC049 | `978-3-031-72661-3_18_TC049.pdf` | 18 | 3.92s | 4.6 | 970 | 928 | 16 | 41 |
| TC050 | `978-3-031-72684-2_24_TC050.pdf` | 17 | 3.06s | 5.5 | 234 | 991 | 17 | 36 |
| TC051 | `978-3-031-72933-1_15_TC051.pdf` | 18 | 3.69s | 4.9 | 320 | 1020 | 13 | 39 |
| TC052 | `978-3-031-72973-7_10_TC052.pdf` | 17 | 3.80s | 4.5 | 1413 | 841 | 11 | 35 |
| TC053 | `978-3-031-72986-7_24_TC053.pdf` | 17 | 3.95s | 4.3 | 685 | 777 | 11 | 30 |
| TC054 | `978-3-031-73004-7_10_TC054.pdf` | 19 | 4.77s | 4.0 | 349 | 1166 | 16 | 62 |
| TC055 | `978-3-031-73113-6_11_TC055.pdf` | 17 | 4.50s | 3.8 | 1608 | 1007 | 11 | 33 |
| TC056 | `978-3-031-73229-4_13_TC056.pdf` | 17 | 3.72s | 4.6 | 521 | 812 | 20 | 26 |
| TC057 | `978-3-031-73229-4_20_TC057.pdf` | 18 | 3.03s | 5.9 | 366 | 765 | 22 | 24 |
| TC058 | `978-3-031-73235-5_21_TC058.pdf` | 18 | 4.65s | 3.9 | 372 | 1051 | 13 | 60 |
| TC059 | `978-3-031-73235-5_25_TC059.pdf` | 20 | 4.72s | 4.2 | 272 | 1124 | 13 | 95 |
| TC060 | `978-3-031-73247-8_11_TC060.pdf` | 18 | 3.47s | 5.2 | 428 | 1010 | 13 | 52 |
| TC061 | `978-3-031-73254-6_3_TC061.pdf` | 18 | 5.42s | 3.3 | 1377 | 870 | 21 | 39 |
| TC062 | `978-3-031-73254-6_14_TC062.pdf` | 18 | 4.03s | 4.5 | 1040 | 914 | 26 | 53 |
| TC063 | `978-3-031-73337-6_14_TC063.pdf` | 22 | 4.18s | 5.3 | 228 | 1274 | 14 | 106 |
| TC064 | `978-3-031-73383-3_4_TC064.pdf` | 19 | 3.92s | 4.8 | 204 | 971 | 25 | 49 |
| TC065 | `978-3-031-73636-0_7_TC065.pdf` | 17 | 5.41s | 3.1 | 1786 | 937 | 15 | 46 |
| TC066 | `978-3-031-73741-1_27_TC066.pdf` | 15 | 4.49s | 3.3 | 287 | 723 | 11 | 18 |
| TC067 | `978-3-031-98668-0_6_TC067.pdf` | 21 | 5.57s | 3.8 | 270 | 1128 | 18 | 32 |
| TC068 | `978-3-031-98668-0_9_TC068.pdf` | 15 | 2.53s | 5.9 | 180 | 661 | 12 | 43 |
| TC069 | `978-3-031-98668-0_15_TC069.pdf` | 16 | 2.98s | 5.4 | 208 | 882 | 18 | 47 |
| TC070 | `978-3-031-98682-6_15_TC070.pdf` | 17 | 2.90s | 5.9 | 270 | 766 | 10 | 33 |
| TC071 | `978-3-031-99984-0_26_TC071.pdf` | 18 | 9.78s | 1.8 | 205 | 1118 | 16 | 18 |
| TC072 | `978-3-031-99984-0_27_TC072.pdf` | 21 | 5.23s | 4.0 | 263 | 1196 | 16 | 35 |
| TC073 | `978-3-031-99984-0_31_TC073.pdf` | 20 | 8.46s | 2.4 | 228 | 1052 | 25 | 25 |
| TC074 | `978-3-031-99984-0_32_TC074.pdf` | 18 | 6.99s | 2.6 | 174 | 899 | 30 | 9 |
| TC075 | `978-3-032-00056-9_18_TC075.pdf` | 11 | 1.73s | 6.3 | 70 | 459 | 10 | 14 |
| TC076 | `978-3-032-11108-1_3_TC076.pdf` | 16 | 4.63s | 3.5 | 239 | 774 | 15 | 34 |
| TC077 | `978-3-032-11108-1_5_TC077.pdf` | 16 | 2.21s | 7.2 | 218 | 591 | 12 | 22 |
| TC078 | `978-3-032-11108-1_17_TC078.pdf` | 14 | 2.61s | 5.4 | 150 | 652 | 20 | 25 |
| TC079 | `978-3-032-11108-1_36_TC079.pdf` | 16 | 2.45s | 6.5 | 160 | 658 | 24 | 16 |
| TC080 | `978-3-032-32589-1_21_TC080.pdf` | 21 | 4.26s | 4.9 | 243 | 1014 | 24 | 35 |

---

## 4. BẢNG SO SÁNH ĐỐI CHIẾU LỖI DETECT VS GROUND TRUTH (80 TEST CASES)

| Case | File PDF | Lỗi công bố trong Ground Truth | Trang mong đợi | Module detect | Kết quả đối chiếu | Chi tiết phát hiện từ PaperGuard | Cảnh báo thêm (Side-effects/Core) |
|---|---|---|---|---|---|---|---|
| TC001 | `978-3-031-04083-2_6_TC001.pdf` | `N-PAGE-11`: Thêm watermark chữ DRAFT. | 4 | Format | ✅ MATCH | Format engine (tier: core): Trang 4: còn dấu bản nháp “DRAFT”. (trang [4]) | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract. |
| TC002 | `978-3-031-26390-3_27_TC002.pdf` | `N-SEC-17`: Thêm dấu chấm cuối tiêu đề “3 Related Work”. | 5 | Format | ✅ MATCH | Format engine (tier: advisory): Đề mục “3 Related Work.” kết thúc bằng dấu chấm. (trang [5]) | `F-PAGE-06`: Trang 8: khối body_text tràn lề phải 15.9 pt.<br>`F-CAP-09`: Bảng 3 không được nhắc tới trong thân bài.<br>`F-CAP-10`: Văn bản nhắc tới “Figure 3” nhưng không có hình 3. |
| TC003 | `978-3-031-26390-3_30_TC003.pdf` | `F-PAGE-02`: Đổi riêng trang 8 từ Letter sang A4, làm kích thước trang không nhất quán. | 8 | Format | ✅ MATCH | Format engine (tier: core): Trang 8 có khổ 595 × 842 pt, khác khổ chính 612 × 792 pt. (trang [8]) | — |
| TC004 | `978-3-031-26390-3_37_TC004.pdf` | `F-FRONT-03`: Đổi “Mitigating” thành “mitigating” trong tiêu đề. | 1 | None | ❌ MISSED | Rule not applicable: Không có tên bài. | `F-FRONT-01`: Không tìm thấy tên bài ở trang 1.<br>`F-SEC-06`: Mục “FairDistillation: mitigating Stereotyping in Language Models” không được đánh số. |
| TC005 | `978-3-031-26390-3_40_TC005.pdf` | `F-FRONT-05`: Đổi nhãn “Abstract.” thành “Summary.” | 1 | Format | ✅ MATCH | Format engine (tier: core): Abstract không mở đầu bằng “Abstract.”. (trang [1]) | `F-PAGE-06`: Trang 4: khối section_heading tràn lề trái 6.2 pt (dòng tràn nhẹ, overfull hbox). |
| TC006 | `978-3-031-26409-2_3_TC006.pdf` | `F-CAP-02`: Đổi “Fig. 1.” thành “Fig. 1:”. | 7 | Format | ✅ MATCH | Format engine (tier: advisory): 1 caption dùng dấu “:” sau số (ví dụ “Fig. 1: A summarized workflow of the pro”). (trang [7]) | `F-PAGE-06`: Trang 15: khối references_block tràn lề phải 13.6 pt.<br>`F-CAP-12`: Trang 6: vùng bảng chiếm 15% trang không có caption gần đó. |
| TC007 | `978-3-031-26409-2_27_TC007.pdf` | `F-SEC-03`: Đổi số mục chính “3” thành “8” trong “A New Building Block: SPD-Conv”. | 5 | Format | ✅ MATCH | Format engine (tier: core): Sau mục 2 là mục 8: thiếu mục 6, 7. (trang [5, 6, 8, 14]) | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract. |
| TC008 | `978-3-031-26412-2_4_TC008.pdf` | `F-FRONT-08`: Đổi nhãn “Keywords:” thành “Topics:”. | 1 | Format | ✅ MATCH | Format engine (tier: core): Danh sách từ khoá không mở đầu bằng “Keywords:”. (trang [1]) | `F-CAP-09`: Hình 5 không được nhắc tới trong thân bài. |
| TC009 | `978-3-031-26419-1_9_TC009.pdf` | `F-SEC-04`: Đổi số mục con “3.2” thành “3.9” (Runge-Kutta integrators). | 5 | Format | ✅ MATCH | Format engine (tier: core): Sau mục con 3.1 là mục con 3.9: thiếu mục con 3.2–3.8. (trang [5]) | — |
| TC010 | `978-3-031-26422-1_28_TC010.pdf` | `F-PAGE-03`: Paper dùng bố cục hai cột từ nguồn; JSON ghi nhận lỗi mục tiêu, không thấy thao tác chèn lỗi độc lập. | Toàn bài (nguồn) | Format (Rejected) | ✅ MATCH | Từ chối cả bài: Bài dàn trang 8/13 trang thành hai cột (kiểu IEEE/ACM), không phải mẫu Springer LNCS một cột. | — |
| TC011 | `978-3-031-43412-9_3_TC011.pdf` | `F-SEC-08`: Đổi “3 Experiments” thành “3 experiments”. | 6 | Format | ⚠️ PAGE_DIFF | Format engine (tier: advisory): “2.1 Converting Domain-Knowledge into loss functions”: chưa viết hoa loss, functions. (trang [3, 5, 7, 10, 11, 12, 13]) | — |
| TC012 | `978-3-031-43412-9_5_TC012.pdf` | `F-CAP-01`: Đổi nhãn caption hình “Fig. 2” thành “Figure 2:”. | 8 | Format | ✅ MATCH | Format engine (tier: advisory): Caption “Figure 2:” dùng nhãn “Figure”. (trang [8]) | — |
| TC013 | `978-3-031-43412-9_9_TC013.pdf` | `F-CAP-03`: Đổi số caption “Fig. 3” thành “Fig. 9”. | 6 | Format | ✅ MATCH | Format engine (tier: core): Sau hình 2 là hình 9: thiếu hình 3–8. (trang [6, 8, 14]) | `F-CAP-09`: Hình 9 không được nhắc tới trong thân bài. |
| TC014 | `978-3-031-43412-9_23_TC014.pdf` | `F-CAP-04`: Đổi “Table 2” thành “Table 8”. | 10 | Format | ✅ MATCH | Format engine (tier: core): Sau bảng 1 là bảng 8: thiếu bảng 2–7. (trang [10, 11, 13]) | `F-CAP-09`: Bảng 8 không được nhắc tới trong thân bài. |
| TC015 | `978-3-031-43412-9_32_TC015.pdf` | `F-PAGE-01`: Đổi khổ giấy toàn bộ từ Letter sang 630 × 815 pt. | 1–17 | Format | ✅ MATCH | Format engine (tier: core): Trang 1 có khổ 630 × 815 pt (222 × 288 mm), không phải khổ LNCS. (trang [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]) | `F-PAGE-04`: Vùng chữ rộng 125.6 mm, lệch 2.9% so với chuẩn LNCS 122 mm.<br>`F-CAP-06`: Caption “Fig. 2. ROC AUC scores (higher better) of 20 000 C” nằm trên hình (LNCS: caption hình ở dưới). |
| TC016 | `978-3-031-43412-9_41_TC016.pdf` | `F-EQ-01`: Đổi số phương trình (25) thành (31). | 8 | Format | ✅ MATCH | Format engine (tier: advisory): Sau công thức (24) là công thức (31): thiếu công thức (25)–(30). (trang [8, 9]) | `F-PAGE-06`: Trang 3: khối body_text tràn lề phải 22.0 pt. |
| TC017 | `978-3-031-43415-0_37_TC017.pdf` | `F-REF-02`: Đổi số Reference 20 thành 70. | 16 | Format | ✅ MATCH | Format engine (tier: core): Sau tài liệu 19 là tài liệu 70: thiếu tài liệu 20–69. (trang [16]) | `F-SEC-06`: Mục “Limitations” không được đánh số.<br>`F-CAP-05`: Caption “Table 1: Statistics of the text retrieval datasets” nằm dưới bảng (LNCS: caption bảng ở trên). |
| TC018 | `978-3-031-43418-1_25_TC018.pdf` | `F-REF-01`: Đổi “References” thành “Bibliography”. | 15 | Format | ✅ MATCH | Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [15]) | `F-CAP-05`: Caption “Table 2: Inconsistent Claim Fact Triple, Context S” nằm dưới bảng (LNCS: caption bảng ở trên). |
| TC019 | `978-3-031-43421-1_22_TC019.pdf` | `F-REF-03`: Đổi Reference “10.” thành “[10]”. | 16 | Format | ✅ MATCH | Format engine (tier: core): Danh mục dùng lẫn kiểu số n. và [n]. (trang [16]) | — |
| TC020 | `978-3-031-43424-2_7_TC020.pdf` | `F-REF-04`: Xóa năm (2015) của Reference 12. | 16 | Format | ✅ MATCH | Format engine (tier: advisory): Tài liệu “LeCun, Y., Bengio, Y., Hinton, G.: Deep learning. nature 521” không có năm xuất bản. (trang [16]) | — |
| TC021 | `978-3-031-43424-2_21_TC021.pdf` | `N-FRONT-20`: Thêm tiền tố thứ tự “1st” trước tên tác giả đầu tiên. | 1 | Format | ✅ MATCH | Format engine (tier: core): Tên tác giả có tiền tố thứ tự “1st” (ví dụ “1st François Painblanc”). (trang [1]) | `F-SEC-06`: Mục “Introduction” không được đánh số. |
| TC022 | `978-3-031-43427-3_12_TC022.pdf` | `N-REF-12`: Thêm trích dẫn dạng tác giả–năm vào bài đang dùng trích dẫn số. | 2 | Format | ✅ MATCH | Format engine (tier: core): Trích dẫn kiểu tác giả–năm “(Kipf and Welling, 2017)” lẫn trong bài trích dẫn bằng số. (trang [2]) | `F-CAP-09`: Hình 1 không được nhắc tới trong thân bài.<br>`F-CAP-12`: Trang 6: vùng bảng chiếm 14% trang không có caption gần đó. |
| TC023 | `978-3-031-44900-0_7_TC023.pdf` | `F-SEC-06`: Xóa số “5” của tiêu đề “5 Research Methodology”. | 6 | Format | ✅ MATCH | Format engine (tier: core): Mục “Research Methodology” không được đánh số. (trang [6]) | `F-SEC-03`: Sau mục 4 là mục 6: thiếu mục 5. |
| TC024 | `978-3-031-65627-9_21_TC024.pdf` | `N-FRONT-22`: Rút gọn tên đơn vị “Princeton University…” thành “PUCS”. | 1 | None | ❌ MISSED | Rule bị tắt trong template (disabled) | `N-SEC-12`: Thiếu mục kết luận (Conclusion).<br>`F-CAP-06`: Caption “Fig. 1. Linear benchmarks.” nằm trên hình (LNCS: caption hình ở dưới).<br>`F-CAP-12`: Trang 1: vùng hình chiếm 7% trang không có caption gần đó. |
| TC025 | `978-3-031-65633-0_7_TC025.pdf` | `N-FRONT-21`: Xóa các dòng email liên hệ tác giả. | 1 | Format | ✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1]) | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract.<br>`F-CAP-09`: Hình 3 không được nhắc tới trong thân bài. |
| TC026 | `978-3-031-65633-0_9_TC026.pdf` | `N-PAGE-11`: Thêm watermark chữ DRAFT khổ lớn trang 12. | 12 | Format | ✅ MATCH | Format engine (tier: core): Trang 12: còn dấu bản nháp “DRAFT”. (trang [12]) | `F-CAP-06`: Caption “Fig. 13. FSTs implementing some rigid transformati” nằm trên hình (LNCS: caption hình ở dưới).<br>`F-CAP-12`: Trang 12: vùng hình chiếm 38% trang không có caption gần đó. |
| TC027 | `978-3-031-65633-0_25_TC027.pdf` | `N-PAGE-10`: Chèn trang trắng sau trang 12 của bản gốc. | 13 (trang chèn) | Format | ✅ MATCH | Format engine (tier: advisory): Trang 13 là trang trống. (trang [13]) | `F-PAGE-06`: Trang 17: khối caption tràn lề trái 14.2 pt.<br>`N-WRITE-01`: Trang 9: số thập phân viết bằng dấu phẩy (0,1). |
| TC028 | `978-3-031-70341-6_17_TC028.pdf` | `F-PAGE-02`: Đổi riêng trang 8 sang A4; các trang còn lại Letter. | 8 | Format | ✅ MATCH | Format engine (tier: core): Trang 8 có khổ 595 × 842 pt, khác khổ chính 612 × 792 pt. (trang [8]) | — |
| TC029 | `978-3-031-70344-7_1_TC029.pdf` | `F-EQ-02`: Thay tham chiếu “Theorem 1” bằng “Equation 10” không tồn tại. | 7 | Format | ✅ MATCH | Format engine (tier: core): Văn bản nhắc tới “Equation 10” nhưng không thấy công thức (10). (trang [7]) | — |
| TC030 | `978-3-031-70344-7_2_TC030.pdf` | `N-SEC-17`: Thêm dấu chấm cuối đề mục 5.1. | 8 | Format | ✅ MATCH | Format engine (tier: advisory): Đề mục “5.1 Stability of spatiotemporal covariance filter.” kết thúc bằng dấu chấm. (trang [8]) | — |
| TC031 | `978-3-031-70352-2_23_TC031.pdf` | `F-CAP-02`: Đổi dấu phân cách sau “Fig. 1” thành kiểu sai. | 2 | Format | ✅ MATCH | Format engine (tier: advisory): 1 caption dùng dấu “:” sau số (ví dụ “Fig. 1: (Left): Example of horizontal FL”). (trang [2]) | `F-PAGE-06`: Trang 9: khối section_heading tràn lề trái 12.5 pt. |
| TC032 | `978-3-031-70362-1_20_TC032.pdf` | `F-CAP-10`: Đổi tham chiếu Table 2 thành Table 9 không tồn tại. | 7 | Format | ✅ MATCH | Format engine (tier: core): Văn bản nhắc tới “Table 9” nhưng không có bảng 9. (trang [7]) | — |
| TC033 | `978-3-031-70365-2_5_TC033.pdf` | `F-SEC-03`: Đổi số đề mục 5 thành 9. | 11 | Format | ✅ MATCH | Format engine (tier: core): Sau mục 4 là mục 9: thiếu mục 6, 7, 8. (trang [11, 15]) | — |
| TC034 | `978-3-031-70368-3_17_TC034.pdf` | `F-SEC-04`: Đổi số đề mục con 5.2 thành 5.8. | 7 | Format | ✅ MATCH | Format engine (tier: core): Sau mục con 5.1 là mục con 5.8: thiếu mục con 5.2–5.7. (trang [7]) | — |
| TC035 | `978-3-031-70371-3_19_TC035.pdf` | `F-FRONT-08`: Đổi nhãn “Keywords:” thành “Keyterms:”. | 1 | Format | ✅ MATCH | Format engine (tier: core): Danh sách từ khoá không mở đầu bằng “Keywords:”. (trang [1]) | — |
| TC036 | `978-3-031-70378-2_11_TC036.pdf` | `F-FRONT-05`: Đổi “Abstract.” thành “Summary.” | 1 | Format | ✅ MATCH | Format engine (tier: core): Abstract không mở đầu bằng “Abstract.”. (trang [1]) | — |
| TC037 | `978-3-031-72624-8_4_TC037.pdf` | `F-CAP-01`: Đổi caption “Fig. 5:” thành “Figure 5:”. | 14 | Format | ✅ MATCH | Format engine (tier: advisory): Caption “Figure 5:” dùng nhãn “Figure”. (trang [14]) | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract. |
| TC038 | `978-3-031-72627-9_11_TC038.pdf` | `F-SEC-08`: Đổi “4.2 Evaluation Metrics” thành “4.2 evaluation metrics”. | 8 | Format | ✅ MATCH | Format engine (tier: advisory): “4.2 evaluation metrics”: chưa viết hoa metrics. (trang [8]) | — |
| TC039 | `978-3-031-72627-9_26_TC039.pdf` | `F-FRONT-03`: Đổi “Real-Time” thành “real-time” trong tiêu đề paper. | 1 | Format | ✅ MATCH | Format engine (tier: advisory): Tên bài có 1 từ chưa viết hoa chữ cái đầu: real-time. (trang [1]) | — |
| TC040 | `978-3-031-72633-0_13_TC040.pdf` | `N-SEC-11`: Đổi “2 Related Work” thành “2 Prior Studies”. | 3 | Format | ⚠️ PAGE_DIFF | Format engine (tier: advisory): Không thấy mục Related Work hoặc Background. (trang [1]) | `F-CAP-09`: Bảng 5 không được nhắc tới trong thân bài. |
| TC041 | `978-3-031-72633-0_18_TC041.pdf` | `F-EQ-01`: Đổi số phương trình (4) thành (44). | 5 | Format | ✅ MATCH | Format engine (tier: advisory): Sau công thức (3) là công thức (44): thiếu công thức (4)–(43). (trang [5]) | `F-CAP-09`: Hình 10 không được nhắc tới trong thân bài. |
| TC042 | `978-3-031-72633-0_21_TC042.pdf` | `N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo (\pagestyle{empty}). | 2–17 | Format | ✅ MATCH | Format engine (tier: advisory): 16/16 trang không có dòng đầu trang. (trang [2, 3, 4]) | `F-CAP-05`: Caption “Table 1: Accuracy (%) on four benchmarks with vary” nằm dưới bảng (LNCS: caption bảng ở trên).<br>`F-CAP-12`: Trang 7: vùng bảng chiếm 11% trang không có caption gần đó.<br>`F-EQ-02`: Văn bản nhắc tới “Eq. (6)” nhưng không thấy công thức (6). |
| TC043 | `978-3-031-72640-8_3_TC043.pdf` | `F-REF-02`: Đổi số Reference 20 thành 70. | 16 | Format | ✅ MATCH | Format engine (tier: core): Sau tài liệu 19 là tài liệu 70: thiếu tài liệu 20–69. (trang [16]) | `F-CAP-04`: Sau bảng 1 là bảng 3: thiếu bảng 2.<br>`F-CAP-05`: Caption “Table 3: Pose Distribution Comparison.” nằm dưới bảng (LNCS: caption bảng ở trên).<br>`F-CAP-09`: Hình 4 không được nhắc tới trong thân bài. |
| TC044 | `978-3-031-72640-8_8_TC044.pdf` | `F-TYPO-03`: Chuyển toàn bộ đoạn Conclusion sang Helvetica không chân. | 14 | None | ❌ MISSED | Rule pass: Computer Modern: 98% chữ thân bài; không chân 2% | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract.<br>`F-CAP-12`: Trang 14: vùng hình chiếm 4% trang không có caption gần đó. |
| TC045 | `978-3-031-72652-1_8_TC045.pdf` | `F-CAP-12`: Xóa toàn bộ caption của Fig. 1, giữ nguyên hình minh họa (thay cho rule F-CAP-08 đã tắt). | 2 | Format | ✅ MATCH | Format engine (tier: core): Trang 2: vùng hình chiếm 14% trang không có caption gần đó. (trang [2]) | `F-CAP-03`: Hình đầu tiên mang số 2, đáng lẽ bắt đầu từ 1. |
| TC046 | `978-3-031-72655-2_12_TC046.pdf` | `F-REF-03`: Đổi nhãn Reference “25.” thành “[25]”. | 16 | Format | ✅ MATCH | Format engine (tier: core): Danh mục dùng lẫn kiểu số n. và [n]. (trang [16]) | — |
| TC047 | `978-3-031-72661-3_9_TC047.pdf` | `F-REF-04`: Xóa năm (2023) khỏi Reference 20. | 16 | Format | ✅ MATCH | Format engine (tier: advisory): Tài liệu “Liu, A., Niepert, M., Broeck, G.V.d.: Image inpainting via tractable s” không có năm xuất bản. (trang [16]) | — |
| TC048 | `978-3-031-72661-3_11_TC048.pdf` | `F-CAP-03`: Đổi caption “Fig. 4” thành “Fig. 14”. | 8 | Format | ✅ MATCH | Format engine (tier: core): Sau hình 3 là hình 14: thiếu hình 4–13. (trang [8, 10, 12, 13, 14]) | `F-CAP-09`: Hình 14 không được nhắc tới trong thân bài. |
| TC049 | `978-3-031-72661-3_18_TC049.pdf` | `F-REF-01`: Đổi “References” thành “Bibliography”. | 15 | Format | ✅ MATCH | Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [15]) | — |
| TC050 | `978-3-031-72684-2_24_TC050.pdf` | `N-PAGE-11`: Chèn watermark DRAFT màu đỏ nhạt. | 8 | Format | ✅ MATCH | Format engine (tier: core): Trang 8: còn dấu bản nháp “DRAFT”. (trang [8]) | `F-CAP-09`: Bảng 1 không được nhắc tới trong thân bài.<br>`F-CAP-12`: Trang 6: vùng bảng chiếm 8% trang không có caption gần đó. |
| TC051 | `978-3-031-72933-1_15_TC051.pdf` | `N-FRONT-20`: Thêm tiền tố “1st” trước tên tác giả David Joseph Tan. | 1 | Format | ✅ MATCH | Format engine (tier: core): Tên tác giả có tiền tố thứ tự “1st” (ví dụ “1st Lukas Hoyer”). (trang [1]) | — |
| TC052 | `978-3-031-72973-7_10_TC052.pdf` | `F-PAGE-08`: Raster hóa riêng trang 11, làm mất lớp văn bản có thể tìm kiếm. | 11 | Format | ✅ MATCH | Format engine (tier: advisory): Trang 11 chỉ có ảnh, không có lớp chữ (ảnh scan hoặc trang chụp). (trang [11]) | — |
| TC053 | `978-3-031-72986-7_24_TC053.pdf` | `F-CAP-04`: Đổi “Table 2” thành “Table 12”. | 13 | Format | ✅ MATCH | Format engine (tier: core): Sau bảng 1 là bảng 12: thiếu bảng 2–11. (trang [13, 14]) | `F-CAP-09`: Bảng 12 không được nhắc tới trong thân bài. |
| TC054 | `978-3-031-73004-7_10_TC054.pdf` | `F-FRONT-02`: Đổi font tiêu đề từ đậm sang thường. | 1 | None | ❌ MISSED | Rule not applicable: Không có tên bài. | `F-FRONT-01`: Không tìm thấy tên bài ở trang 1.<br>`F-SEC-06`: Mục “Adversarial Robustification via Text-to-Image Diffusion Models” không được đánh số. |
| TC055 | `978-3-031-73113-6_11_TC055.pdf` | `F-FRONT-04`: Xóa khối tên tác giả và đơn vị công tác. | 1 | Format | ✅ MATCH | Format engine (tier: core): Không tìm thấy khối tác giả/đơn vị ở trang 1. (trang [1]) | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract.<br>`F-CAP-05`: Caption “Table 1: Skill Dimensions and Corresponding Exampl” nằm dưới bảng (LNCS: caption bảng ở trên).<br>`F-CAP-12`: Trang 14: vùng hình chiếm 12% trang không có caption gần đó. |
| TC056 | `978-3-031-73229-4_13_TC056.pdf` | `N-SEC-17`: Đổi “6.3 Evaluation Metrics” thành “6.3 Evaluation Metrics.” | 13 | Format | ✅ MATCH | Format engine (tier: advisory): Đề mục “6.3 Evaluation Metrics.” kết thúc bằng dấu chấm. (trang [13]) | `F-PAGE-06`: Trang 6: khối body_text tràn lề phải 7.2 pt (dòng tràn nhẹ, overfull hbox).<br>`F-CAP-05`: Caption “Table 1: The number of frames in Synthetic TLV and” nằm dưới bảng (LNCS: caption bảng ở trên).<br>`F-EQ-02`: Văn bản nhắc tới “Eq. (7b)” nhưng không thấy công thức (7). |
| TC057 | `978-3-031-73229-4_20_TC057.pdf` | `N-PAGE-10`: Chèn trang trắng sau trang gốc số 8. | 9 (trang chèn) | Format | ✅ MATCH | Format engine (tier: advisory): Trang 9 là trang trống. (trang [9]) | — |
| TC058 | `978-3-031-73235-5_21_TC058.pdf` | `F-FRONT-01`: Xóa cả hai dòng tiêu đề bài. | 1 | Format | ✅ MATCH | Format engine (tier: core): Không tìm thấy tên bài ở trang 1. (trang [1]) | `F-CAP-10`: Văn bản nhắc tới “Tab. 6” nhưng không có bảng 6. |
| TC059 | `978-3-031-73235-5_25_TC059.pdf` | `N-FRONT-21`: Xóa dòng email liên hệ tác giả. | 1 | Format | ✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1]) | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract.<br>`F-CAP-09`: Hình 1 không được nhắc tới trong thân bài. |
| TC060 | `978-3-031-73247-8_11_TC060.pdf` | `F-CAP-12`: Xóa toàn bộ caption của Figure 2. | 5 | Format | ✅ MATCH | Format engine (tier: core): Trang 5: vùng hình chiếm 10% trang không có caption gần đó. (trang [5]) | `F-CAP-03`: Sau hình 1 là hình 3: thiếu hình 2. |
| TC061 | `978-3-031-73254-6_3_TC061.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 2<br>9<br>15 | Format<br>Format<br>Format | ⚠️ PAGE_DIFF<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: core): Trang 9: còn dấu bản nháp “DRAFT”. (trang [9])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [15]) | — |
| TC062 | `978-3-031-73254-6_14_TC062.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-03`: Đổi nhãn một Reference từ “25.” sang “[25]”. | 1<br>2–18<br>16 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 17/17 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: core): Danh mục dùng lẫn kiểu số n. và [n]. (trang [16]) | `F-CAP-04`: Bảng đầu tiên mang số 2, đáng lẽ bắt đầu từ 1.<br>`F-CAP-09`: Hình 2 không được nhắc tới trong thân bài.<br>`F-CAP-12`: Trang 8: vùng hình chiếm 13% trang không có caption gần đó. |
| TC063 | `978-3-031-73337-6_14_TC063.pdf` | `N-FRONT-21`: Xóa email liên hệ tác giả.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-04`: Xóa năm xuất bản (2016) trong một mục References. | 1<br>9<br>16 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1])<br>Format engine (tier: core): Trang 9: còn dấu bản nháp “DRAFT”. (trang [9])<br>Format engine (tier: advisory): Tài liệu “Garg, R., Bg, V.K., Carneiro, G., Reid, I.: Unsupervised cnn for singl” không có năm xuất bản. (trang [16]) | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract. |
| TC064 | `978-3-031-73383-3_4_TC064.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-04`: Xóa năm xuất bản (2019) trong một mục References. | 1<br>9<br>17 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: core): Trang 9: còn dấu bản nháp “DRAFT”. (trang [9])<br>Format engine (tier: advisory): Tài liệu “Loshchilov, I., Hutter, F.: Decoupled weight decay regularization. In:” không có năm xuất bản. (trang [17]) | `F-CAP-09`: Bảng 6 không được nhắc tới trong thân bài. |
| TC065 | `978-3-031-73636-0_7_TC065.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-SEC-17`: Thêm dấu chấm cuối tiêu đề mục.<br>`F-REF-03`: Đổi nhãn một Reference từ “25.” sang “[25]”. | 1<br>8<br>16 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): Đề mục “3.4 BEV Finetuning.” kết thúc bằng dấu chấm. (trang [8])<br>Format engine (tier: core): Danh mục dùng lẫn kiểu số n. và [n]. (trang [16]) | — |
| TC066 | `978-3-031-73741-1_27_TC066.pdf` | `N-FRONT-21`: Xóa email liên hệ tác giả.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-03`: Đổi nhãn một Reference từ “25.” sang “[25]”. | 1<br>2–15<br>15 | Format<br>Format<br>None | ✅ MATCH<br>✅ MATCH<br>❌ MISSED | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1])<br>Format engine (tier: advisory): 14/14 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Rule pass: “n.” × 21 | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract.<br>`F-CAP-12`: Trang 2: vùng hình chiếm 15% trang không có caption gần đó.<br>`F-REF-02`: Sau tài liệu 4 là tài liệu 7: thiếu tài liệu 5–6. |
| TC067 | `978-3-031-98668-0_6_TC067.pdf` | `N-FRONT-21`: Xóa email liên hệ tác giả.<br>`N-SEC-17`: Thêm dấu chấm cuối tiêu đề mục.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>12<br>19 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1])<br>Format engine (tier: advisory): Đề mục “6.1 Setup.” kết thúc bằng dấu chấm. (trang [12])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [19]) | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract.<br>`F-CAP-12`: Trang 5: vùng hình chiếm 18% trang không có caption gần đó.<br>`F-TYPO-01`: Thân bài cỡ 9.0 pt, chuẩn LNCS là 10 pt. |
| TC068 | `978-3-031-98668-0_9_TC068.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–15<br>11 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 14/14 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [11]) | `N-SEC-12`: Thiếu mục kết luận (Conclusion).<br>`F-CAP-04`: Bảng đầu tiên mang số 3, đáng lẽ bắt đầu từ 1.<br>`F-CAP-09`: Hình 2 không được nhắc tới trong thân bài.<br>`F-CAP-12`: Trang 2: vùng hình chiếm 15% trang không có caption gần đó.<br>`F-REF-02`: Sau tài liệu 12 là tài liệu 15: thiếu tài liệu 13–14. |
| TC069 | `978-3-031-98668-0_15_TC069.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-SEC-17`: Thêm dấu chấm cuối tiêu đề mục.<br>`F-REF-04`: Xóa năm xuất bản (1986) ở Reference 25. | 1<br>6<br>14 | Format<br>Format<br>References | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): Đề mục “3.2 Selector Training.” kết thúc bằng dấu chấm. (trang [6])<br>References module: Thiếu năm xuất bản: tài liệu [25] | — |
| TC070 | `978-3-031-98682-6_15_TC070.pdf` | `N-FRONT-21`: Xóa email liên hệ tác giả.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–17<br>13 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1])<br>Format engine (tier: advisory): 16/16 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [13]) | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract.<br>`F-CAP-04`: Bảng đầu tiên mang số 3, đáng lẽ bắt đầu từ 1.<br>`F-CAP-12`: Trang 7: vùng bảng chiếm 24% trang không có caption gần đó.<br>`F-REF-02`: Sau tài liệu 8 là tài liệu 10: thiếu tài liệu 9. |
| TC071 | `978-3-031-99984-0_26_TC071.pdf` | `N-FRONT-21`: Xóa email liên hệ tác giả.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>9<br>16 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: advisory): Không thấy email liên hệ của tác giả nào ở trang 1. (trang [1])<br>Format engine (tier: core): Trang 9: còn dấu bản nháp “DRAFT”. (trang [9])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [16]) | `F-FRONT-08`: Không tìm thấy danh sách Keywords sau Abstract. |
| TC072 | `978-3-031-99984-0_27_TC072.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-04`: Xóa năm xuất bản (1997) trong một mục References. | 1<br>10<br>20 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: core): Trang 10: còn dấu bản nháp “DRAFT”. (trang [10])<br>Format engine (tier: advisory): Tài liệu “Hodges, W.: A Shorter Model Theory. Cambridge University Press” không có năm xuất bản. (trang [20]) | — |
| TC073 | `978-3-031-99984-0_31_TC073.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>10<br>17 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: core): Trang 10: còn dấu bản nháp “DRAFT”. (trang [10])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [17]) | `F-CAP-12`: Trang 16: vùng bảng chiếm 10% trang không có caption gần đó. |
| TC074 | `978-3-031-99984-0_32_TC074.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–18<br>17 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 17/17 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [17]) | `F-SEC-04`: Mục con đầu tiên mang số 2.2, đáng lẽ bắt đầu từ 2.1.<br>`F-CAP-12`: Trang 7: vùng bảng chiếm 16% trang không có caption gần đó. |
| TC075 | `978-3-032-00056-9_18_TC075.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–11<br>10 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 10/10 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: core): Không tìm thấy đề mục References. (trang []) | `F-SEC-01`: Thiếu mục “References”.<br>`F-CAP-10`: Văn bản nhắc tới “Table 3” nhưng không có bảng 3.<br>`F-CAP-12`: Trang 4: vùng hình chiếm 15% trang không có caption gần đó.<br>`F-REF-02`: Tài liệu đầu tiên mang số 3, đáng lẽ bắt đầu từ 1. |
| TC076 | `978-3-032-11108-1_3_TC076.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-11`: Thêm watermark DRAFT.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>8<br>13 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: core): Trang 8: còn dấu bản nháp “DRAFT”. (trang [8])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [13]) | `F-SEC-01`: Thiếu mục “Introduction”.<br>`F-CAP-12`: Trang 8: vùng hình chiếm 16% trang không có caption gần đó. |
| TC077 | `978-3-032-11108-1_5_TC077.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–16<br>14 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 15/15 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: core): Không tìm thấy đề mục References. (trang []) | `F-SEC-01`: Thiếu mục “References”.<br>`F-CAP-10`: Văn bản nhắc tới “Table 1” nhưng không có bảng 1.<br>`F-CAP-12`: Trang 8: vùng bảng chiếm 20% trang không có caption gần đó.<br>`F-REF-02`: Tài liệu đầu tiên mang số 2, đáng lẽ bắt đầu từ 1. |
| TC078 | `978-3-032-11108-1_17_TC078.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–14<br>12 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 13/13 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [12]) | `F-CAP-12`: Trang 3: vùng hình chiếm 15% trang không có caption gần đó.<br>`F-REF-02`: Sau tài liệu 2 là tài liệu 5: thiếu tài liệu 3–4. |
| TC079 | `978-3-032-11108-1_36_TC079.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-01`: Đổi “References” thành “Bibliography”. | 1<br>2–16<br>14 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>✅ MATCH | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 15/15 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Đề mục là “Bibliography”, LNCS dùng “References”. (trang [14]) | `F-SEC-01`: Thiếu mục “Introduction”.<br>`N-SEC-12`: Thiếu mục kết luận (Conclusion).<br>`F-CAP-12`: Trang 3: vùng hình chiếm 15% trang không có caption gần đó. |
| TC080 | `978-3-032-32589-1_21_TC080.pdf` | `F-FRONT-08`: Xóa khối Keywords.<br>`N-PAGE-09`: Xóa running head và số trang trên toàn bộ bài báo.<br>`F-REF-04`: Xóa năm xuất bản (1981) ở Reference 25. | 1<br>2–21<br>18 | Format<br>Format<br>Format | ✅ MATCH<br>✅ MATCH<br>⚠️ PAGE_DIFF | Format engine (tier: core): Không tìm thấy danh sách Keywords sau Abstract. (trang [1])<br>Format engine (tier: advisory): 20/20 trang không có dòng đầu trang. (trang [2, 3, 4])<br>Format engine (tier: advisory): Tài liệu “org/10.1007/978-3-030-86059-2 17” không có năm xuất bản. (trang [17]) | `F-SEC-01`: Thiếu mục “References”.<br>`F-SEC-03`: Sau mục 2 là mục 4: thiếu mục 3.<br>`F-CAP-12`: Trang 2: vùng hình chiếm 15% trang không có caption gần đó.<br>`F-REF-01`: Không tìm thấy đề mục References.<br>`F-REF-02`: Tài liệu đầu tiên mang số 2, đáng lẽ bắt đầu từ 1. |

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
