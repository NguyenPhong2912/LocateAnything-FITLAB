# Tự chưng cất và tinh chỉnh khối box cho giải mã song song trong LocateAnything-3B

**Đồ án môn Học Máy Ứng Dụng** · Khoa Công nghệ Thông tin, Trường Công nghệ Văn Lang,
Trường Đại học Văn Lang · Giảng viên hướng dẫn: ThS. Nguyễn Thái Anh

| Sinh viên thực hiện | MSSV |
| --- | --- |
| Nguyễn Thành Phong | 2474802010304 |
| Trần An Kỳ | 2474802010460 |
| Nguyễn Ngọc Hân | 2474802010533 |
| Nguyễn Hoàng Hải | 2474802010099 |

[Báo cáo (PDF)](docs/BaoCao_LocateAnything.pdf) · [Slide thuyết trình (PDF)](docs/Slide_LocateAnything.pdf)
· Mã nguồn LaTeX và hình vẽ: [`docs/`](docs/)

Repo chứa toàn bộ mã nguồn nghiên cứu cải thiện chế độ giải mã song song của
[LocateAnything-3B](https://huggingface.co/nvidia/LocateAnything-3B) (NVIDIA, arXiv:2605.27365).
Mọi thí nghiệm chạy trên một GPU Quadro RTX 6000 24 GB (Turing, sm_75) dùng chung của FITLAB.

> Trọng số mô hình, dữ liệu và kết quả chạy **không** có trong repo: giấy phép của NVIDIA chỉ cho
> phép nghiên cứu phi thương mại và không cho phân phối lại trọng số. Xem [Cài đặt](#cài-đặt).

![Khoảng cách giữa fast và slow trên một hóa đơn SROIE](docs/figs/real/qual_small.png)

*Hình 1 (báo cáo). Hóa đơn SROIE, giải mã greedy: fast gốc dừng sau 3 box trên 50 nhãn; fast sau
tự chưng cất C2 v2 đọc gần đủ hóa đơn (F1@0.5 chỉ xét box = 84), sát slow gốc (94). Đây là ảnh có
mức tăng lớn nhất trong các ảnh `bal` có 8 đến 60 nhãn, không phải ảnh điển hình.*

## Tóm tắt

LocateAnything-3B là mô hình ngôn ngữ thị giác sinh box theo khối song song. Ở chế độ **fast**,
mỗi box gồm 6 token được đoán trong một lượt forward nhờ multi-token prediction (MTP), nhanh hơn
chế độ tự hồi quy **slow** 2.2 đến 4.3 lần, nhưng thua slow rất xa trên hóa đơn, chữ trong cảnh và
tài liệu. Đồ án:

1. tái hiện mô hình trên GPU Turing 24 GB dùng chung (fp16 + SDPA thay bfloat16 + FlashAttention-2);
2. xây dựng giao thức đánh giá ghép cặp trên tập con cân bằng (`bal`) của năm bộ dữ liệu;
3. chỉ ra rằng khoảng cách chủ yếu đến từ **box thừa trên nền, box lặp và đối tượng bị bỏ sót**;
   box ghép lai giữa hai đối tượng chỉ chiếm dưới 1 điểm F1 (C5);
4. đề xuất **tự chưng cất** (C2): dùng câu trả lời slow của chính mô hình làm nhãn giả để huấn
   luyện LoRA cho luồng MTP, không cần nhãn người. Phiên bản v2 tăng F1@mIoU của fast trên
   HierText, DocLayNet và Dense200 lần lượt **+2.6, +4.6 và +5.7 điểm**, thu hẹp khoảng cách
   fast–slow trên DocLayNet từ 12.4 xuống 8.3 điểm, không giảm COCO khi giải mã greedy (lấy mẫu:
   −1.0 ± 1.0) và giữ nguyên Acc@0.5 của fast trên RefCOCOg;
5. báo cáo một kết quả âm cho head tọa độ phụ thuộc (C3) và đề xuất tinh chỉnh khối box theo bản
   nháp với LoRA có cổng (C3b).

## Mô hình gốc và ba chế độ giải mã

Ảnh được mã hóa bởi MoonViT, chiếu qua projector rồi vào bộ giải mã Qwen2.5. Mỗi box là một khối
6 token (`<box>`, x1, y1, x2, y2, `</box>`), tọa độ chuẩn hóa về [0, 1000], mỗi giá trị là một token.

| Chế độ | Cách giải mã |
| --- | --- |
| `slow` | Tự hồi quy (next-token prediction, NTP): mỗi lượt forward sinh một token |
| `fast` | MTP: đưa vào cửa sổ `[t, M, M, M, M, M]`, đọc ra cả khối 6 token trong một lượt; bốn tọa độ thực chất được đoán độc lập |
| `hybrid` | MTP, giải mã lại bằng NTP khi khối sai cú pháp hoặc tọa độ lưỡng lự (theo mã nguồn công bố: p < 0.9, có hơn 1 ứng viên tọa độ trong top-4 và độ trải > 60 bin) |

### Câu hỏi nghiên cứu

- **RQ1:** vì sao giải mã song song thua nặng nhất ở bố cục thẳng hàng: do tọa độ lệch vài bin,
  do box ghép lai hay do sinh sai tập box?
- **RQ2:** có thu hẹp được khoảng cách bằng huấn luyện nhẹ trên một GPU 24 GB, không cần nhãn mới
  và không làm giảm điểm trên COCO, RefCOCOg hay không?
- **RQ3:** sự phụ thuộc giữa bốn tọa độ của một box nên được mô hình hóa trong một head nhỏ hay
  bên trong mạng chính?

## Kết quả

Toàn bộ số liệu dưới đây lấy từ [báo cáo](docs/BaoCao_LocateAnything.pdf). Đơn vị F1@mIoU × 100.
Fast và hybrid lấy trung bình 3 seed giải mã, slow giải mã greedy.

### Tái hiện mô hình gốc (tập `bal`)

| Tập | fast | hybrid | slow | Bài báo gốc (f / h / s) | FB | Tốc độ |
| --- | ---: | ---: | ---: | :---: | ---: | ---: |
| SROIE | 38.1 | 38.0 | **66.2** | 38.8 / 39.3 / 64.4 | 6% | 3.6× |
| HierText | 29.5 | 29.7 | **46.6** | 28.8 / 29.1 / 43.2 | 5% | 2.8× |
| DocLayNet | 67.1 | 77.5 | **79.5** | 67.2 / 77.7 / 80.4 | 25% | 3.2× |
| Dense200 | 47.9 | 62.2 | **65.4** | 46.8 / 61.3 / 61.5 | 27% | 4.3× |
| COCO | **77.7** | 77.2 | 77.4 | 52.2 / 54.7 / 55.1 | 18% | 2.2× |

FB: tỉ lệ khối hybrid giải mã lại. Tốc độ: fast so với slow trong cùng lần chạy; với HierText,
Dense200 và phần lớn SROIE, số đo lấy từ lượt chạy có offload một phần nên chỉ để tham khảo.
Bốn tập đầu lệch số của bài báo không quá 4 điểm. COCO cao hơn bài báo vì tập con 50 ảnh thiên về
ảnh ít đối tượng, nên không so được với toàn tập. So với fp32, 99.4 đến 99.7% cặp box có
IoU ≥ 0.95; đỉnh VRAM khi suy luận 7 đến 8 GB.

### Phân tích lỗi C5 (RQ1, tập `dev`)

Số điểm F1@0.5 mà fast lấy lại được nếu tỉ lệ lỗi của từng loại bằng slow (không cộng dồn):

| Tập | Chênh lệch slow − fast | Nền | Bỏ sót | Lệch vị trí | Ghép lai |
| --- | ---: | ---: | ---: | ---: | ---: |
| SROIE | 17.9 | 4.2 | **9.4** | 2.8 | 0.7 |
| HierText | 17.7 | **11.2** | 4.9 | 0.8 | 0.2 |
| DocLayNet | 8.6 | −0.1 | **7.8** | 0.4 | 0.3 |
| Dense200 | 36.4 | 8.7 | **22.9** | 1.4 | 0.1 |
| COCO | 2.1 | **3.1** | 0.0 | −0.2 | 0.0 |

- Box ghép lai chỉ chiếm 1.7 đến 3.2% dự đoán của fast và giải thích tối đa 0.7 điểm.
- Box lặp (IoU ≥ 0.8 với một box khác) chiếm 20.5% dự đoán fast trên HierText, 36% trên Dense200.
- Fast còn đọc sai chữ: F1@0.5 có xét nội dung chữ của fast / slow là 56.9 / 90.4 trên SROIE và
  36.5 / 63.6 trên HierText.
- Ở mức tọa độ (16 165 khối held-out), MTP và NTP chính xác như nhau ở x1 (56.8% lệch ≤ 1 bin).
  Sai số trung bình của MTP là 47.5 bin so với 20.2 của NTP, tức lỗi của MTP là bước nhảy xa sang
  đối tượng khác. Chấm lại bản nháp trong ±8 bin bằng NTP chỉ tăng tỉ lệ ≤ 1 bin từ 58.8 lên 60.4%.

### Tự chưng cất C2 (RQ2, tập `bal`, seed huấn luyện 0)

| Tập | fast gốc | fast C2 v1 | **fast C2 v2** | hybrid gốc | **hybrid C2 v2** | slow gốc | **slow C2 v2** | Khoảng cách gốc | **Khoảng cách C2 v2** |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| SROIE | 38.1 | 41.6 | 39.0 (+0.9) | 38.0 | 39.4 (+1.5) | 66.2 | 66.3 | 28.2 | 27.3 |
| HierText | 29.5 | 30.9 | 32.1 (+2.6) | 29.7 | 32.0 (+2.3) | 46.6 | 47.5 | 17.1 | 15.4 |
| DocLayNet | 67.1 | 73.3 | 71.6 (+4.6) | 77.5 | 80.2 (+2.7) | 79.5 | 79.9 | 12.4 | 8.3 |
| Dense200 | 47.9 | 43.8 | 53.6 (+5.7) | 62.2 | 60.3 (−1.8) | 65.4 | 64.6 | 17.5 | 11.0 |
| COCO | 77.7 | 70.8 | 76.7 (−1.0) | 77.2 | 78.1 (+0.8) | 77.4 | 78.1 | −0.3 | 1.4 |

Trong ngoặc là mức thay đổi của C2 v2 so với gốc, tính từ số chưa làm tròn. Khoảng cách là slow trừ
fast của cùng một mô hình, càng nhỏ càng tốt. Fast C2 v2 trên COCO: 76.7 ± 1.0.

- **Giải mã greedy:** fast C2 v2 trên COCO đạt 77.5 so với 77.3 của gốc (v1: 64.8); fast trên SROIE
  tăng từ 35.2 lên 39.5.
- **RefCOCOg** (400 câu, Acc@0.5): fast giữ nguyên 89.25 (mIoU 76.4 → 76.8); hybrid 91.17 → 90.42
  và slow 90.50 → 90.25, tức giảm 3 và 1 câu.
- Số lượt sinh chạm giới hạn 8192 token trên 2250 lượt giảm từ 37 (gốc) xuống 25 (v1: 90).
- **C2 v1 bị quên:** fast giảm 6.9 điểm trên COCO và 4.1 điểm trên Dense200; 21/200 lượt fast trên
  COCO lặp không kết thúc. Nhánh đối chứng dùng nhãn thật tăng mạnh trên SROIE (fast 61.5, +23.4)
  nhưng sụp trên HierText (18.0) và Dense200 (16.5), và cũng giảm 5.1 điểm trên COCO.
- **C2 v2** sửa ba điểm: nhãn giả cho cả COCO và tăng COCO lên khoảng 35% pool, chỉ huấn luyện
  2 epoch, chọn checkpoint chống quên trên ảnh COCO held-out (`scripts/c2_select.py`).

![Kết quả định tính trên một ảnh Dense200](docs/figs/real/qual_dense.png)

*Hình (báo cáo). Ảnh Dense200, giải mã greedy, F1@0.5 chỉ xét box. Từ trái sang: nhãn thật (54 box),
fast gốc (5 box, F1@0.5 = 10), fast C2 v2 (53 box, F1@0.5 = 97), slow gốc (2 box, F1@0.5 = 4).
Ảnh được chọn, không phải ảnh điển hình.*

### Head tọa độ C3 và tinh chỉnh khối box C3b (RQ3)

- **C3 (kết quả âm):** head nhỏ đoán tuần tự x1 → y1 → x2 → y2 trên trạng thái ẩn của mô hình đóng
  băng (124 040 khối từ 5022 ảnh). Trên 16 165 khối held-out, mIoU chỉ tăng từ 64.6 lên 65.2 (v1) và
  64.9 (v2); hit@0.95 giảm từ 13.4 xuống 13.0 và 13.1; mIoU trên COCO giảm 1.0 đến 1.2 điểm.
- **C3b:** một lượt forward bổ sung đưa bản nháp MTP vào lại đúng vị trí khối để đoán lại bốn tọa
  độ, với LoRA có cổng chỉ bật ở lượt này, nên slow và phần tự hồi quy của hybrid giữ nguyên như mô
  hình gốc. Huấn luyện 3 epoch (3.9 giờ, đỉnh 11.3 GB). Trên khối held-out (epoch 2), lượt tinh chỉnh
  sửa đúng 32% tọa độ bị hỏng kiểu box lân cận, 31% kiểu lệch ngẫu nhiên và giữ nguyên 62% tọa độ
  đúng. F1@mIoU fast greedy trên 40 ảnh held-out tăng 61.49 → 61.70 → 61.86 qua ba epoch. Chưa có
  đánh giá ghép cặp trên tập `bal`.

### Hạn chế

- Mỗi kết quả huấn luyện có một seed được đánh giá đầy đủ trên 50 ảnh mỗi bộ. Với C2 v2, chỉ seed 0
  qua bộ chọn checkpoint (trên 100 ảnh COCO held-out); seed 1 và 2 bị loại.
- Một lần đánh giá đầy đủ (2250 lượt sinh) mất khoảng 7 giờ trên GPU dùng chung; số đo tốc độ chỉ có
  ý nghĩa tương đối.
- Box-GRPO (C1) đã có mã nhưng chưa được chạy.

## Chi tiết huấn luyện C2

| Mục | Giá trị |
| --- | --- |
| Nhãn giả | Câu trả lời slow greedy của mô hình gốc trên 800 ảnh train OCR (795 hợp lệ, 7.9 giờ GPU) |
| Pool v1 | 800 ảnh SROIE / HierText / DocLayNet có nhãn giả + 200 ảnh COCO nhãn thật, tối đa 8 epoch, dừng sớm |
| Pool v2 | 217 / 217 / 218 / 348 ảnh (SROIE / HierText / DocLayNet / COCO), tất cả là nhãn giả, 2 epoch |
| Hàm mất mát | L = L_ntp + L_mtp, tối đa 64 khối mỗi ảnh |
| LoRA | r = 16, α = 32, dropout 0.05, trên q, k, v, o, gate, up, down; trọng số gốc đóng băng |
| Tối ưu | AdamW (weight decay 0), lr 1e-4 cosine, warmup 5%, tích lũy 16, fp16, ≤ 8192 token |
| Tài nguyên | Đỉnh 10.9 GB VRAM, 0.8 đến 2.5 giờ/epoch |

Cấu hình tương ứng: [`configs/c2_ocr.yaml`](configs/c2_ocr.yaml) (v1),
[`configs/c2_ocr_gt.yaml`](configs/c2_ocr_gt.yaml) (đối chứng nhãn thật),
[`configs/c2_v2.yaml`](configs/c2_v2.yaml) (v2), [`configs/c3b_refine.yaml`](configs/c3b_refine.yaml) (C3b).

## Giao thức đánh giá

- **Dữ liệu:** gói Rex-Omni-EvalData gồm SROIE (hóa đơn, ≈53 box/ảnh), HierText (chữ trong cảnh,
  ≈44), DocLayNet (bố cục tài liệu, ≈16), Dense200 (cảnh dày đặc, ≈92) và COCO val2017 (ảnh tự
  nhiên, ≈7), đo bằng F1@mIoU; thêm 400 câu RefCOCOg, đo Acc@0.5, để kiểm tra hiện tượng quên.
- **Tập con:** `bal` gồm 50 ảnh mỗi bộ, lấy mẫu phân tầng theo số box và băm cố định
  ([`configs/subsets/*_bal50_s0.txt`](configs/subsets/)). Phân tích lỗi C5 dùng tập `dev` của giai
  đoạn đầu: 50 ảnh đầu của tập con dev đã sắp theo số box (`configs/subsets/*_dev*_s0.txt`), vốn chỉ
  giữ ảnh COCO có 1 đến 2 đối tượng nên sau đó được thay bằng `bal`. Ảnh train trùng tập đánh giá
  bị loại theo tên tệp, băm nội dung và so khớp điểm ảnh ([`configs/splits/`](configs/splits/)).
- **Chỉ số:** F1@mIoU là trung bình F1 tại IoU 0.50, 0.55, …, 0.95. Chỉ xét box có nhãn xuất hiện
  trong nhãn thật; ghép tham lam theo IoU. COCO dùng bộ đánh giá kiểu COCO của Rex-Omni.
- **Lấy mẫu như bài báo:** temperature 0.7, top-p 0.9, repetition penalty 1.1, tối đa 8192 token;
  3 seed (0–2) và một lần greedy.
- **Ghép cặp:** mọi so sánh cùng ảnh, seed và máy, chỉ khác trọng số hoặc cách giải mã. Yêu cầu bắt
  buộc là không giảm điểm trên COCO và RefCOCOg.

## Mã thí nghiệm

Config, script và comment trong code dùng các mã giai đoạn sau:

| Mã | Nội dung | Vị trí | Trạng thái |
| --- | --- | --- | --- |
| P0 | Smoke test bản chạy trên Turing (fp16 + SDPA so với fp32) | `scripts/smoke_test.py`, `configs/smoke*.yaml` | xong |
| P1 | Đánh giá mô hình gốc, 3 chế độ × (seed 0–2 + greedy) | `configs/p1_*.yaml` | xong (bảng mô hình gốc) |
| P2 | Biến thể repetition penalty (chỉ đổi giải mã) | `src/la/decoding/penalty.py`, `configs/p2_*.yaml` | thử nghiệm, không có trong báo cáo |
| P3 | Kiểm tra bản nháp MTP bằng hàng AR chính xác (chỉ đổi giải mã) | `src/la/decoding/verify.py`, `configs/p3_*.yaml` | thử nghiệm, không có trong báo cáo |
| P4 | Huấn luyện LoRA trên dữ liệu train chính thức, thứ tự box | `src/la/train/`, `configs/p4_*.yaml` | hạ tầng huấn luyện dùng lại cho C2, C3b |
| C1 | Box-GRPO cho chính sách fast | `src/la/train/grpo.py`, `scripts/train_grpo.py`, `configs/c1_doc.yaml` | có mã, chưa chạy |
| C2 | Tự chưng cất AR → song song (v1, v2) và nhánh đối chứng nhãn thật | `src/la/train/distill.py`, `scripts/c2_*.py`, `configs/c2_*.yaml` | **kết quả chính** |
| C3 | Head tọa độ phụ thuộc (v1, v2) | `src/la/heads/`, `scripts/c3_*.py` | kết quả âm |
| C3b | Tinh chỉnh khối box theo bản nháp, LoRA có cổng | `src/la/train/gated_lora.py`, `src/la/decoding/refine.py`, `scripts/c3b_*.py` | đã huấn luyện, chưa đánh giá trên `bal` |
| C5 | Phân tích lỗi theo loại lỗi và theo tọa độ | `scripts/c5_analyze.py` | xong |
| C7 | Bộ điều khiển giải mã học được cho từng khối | `src/la/control/`, `scripts/c7_*.py`, `configs/c7_*.yaml` | thử nghiệm, không có trong báo cáo |

## Cấu trúc repo

```text
src/la/                thư viện chính (import la)
  turing.py, model.py    nạp mô hình fp16 + SDPA với các bản vá cho Turing, gộp adapter, bộ giải mã gốc
  offload.py             offload một phần lớp decoder sang CPU khi GPU dùng chung thiếu VRAM
  config.py, schemas.py  config đánh giá (YAML -> dataclass) và kiểu bản ghi dùng chung
  parse.py, prompts.py, tokens.py, history.py, probes.py
                         đọc câu trả lời, prompt theo tác vụ, token id, thống kê giải mã, kiểm tra tràn fp16
  decoding/              vòng giải mã tương đương mã gốc, penalty (P2), verify (P3), refine (C3b)
  metrics/               F1@IoU tương thích LA/Rex-Omni, bộ đánh giá COCO, pointing, chuẩn hóa chữ
  data/                  danh sách bộ dữ liệu, loader Rex-Omni, loader train chính thức, RefCOCOg, split
  runner/                chạy đánh giá (resume, xử lý OOM/thiếu VRAM), thư mục run, seed, tiện ích GPU
  train/                 LoRA, mặt nạ kép NTP+MTP bằng SDPA, chưng cất C2, refine C3b + LoRA có cổng, GRPO (C1)
  heads/                 head tọa độ C3 v1/v2 (kết quả âm, giữ lại cho báo cáo)
  control/               bộ điều khiển giải mã C7
scripts/
  smoke_test.py, eval.py, train.py, score.py, aggregate.py   điểm chạy chính
  c2_*.py, c3_*.py, c3b_*.py, c5_analyze.py, c7_*.py, train_grpo.py   công cụ theo từng thí nghiệm
  run_*.sh, queue.sh, side_worker.sh, c2_watchdog.sh, chain_hooks/    chạy job trên GPU dùng chung
  download_*.sh, check_data.py, build_subsets.py, build_refcocog_subset.py   tải dữ liệu, trọng số, tạo tập con
  colab_pack.py, colab/  đóng gói một lần huấn luyện để chạy trên máy Colab
  demo_server.py, demo_static/   demo web trực tiếp (mô hình gốc, HTTP server thư viện chuẩn)
configs/               mỗi thí nghiệm một file YAML
  subsets/               tập con đánh giá cố định (mini / dev / bal, phân tầng, seed 0)
  splits/                split train/đánh giá, danh sách ảnh trùng giữa train và đánh giá
env/                   requirements, lock file, setup_venv.sh, fitlab.env (đường dẫn), ghi chú tải dữ liệu
docs/                  báo cáo LaTeX và slide Beamer (mã nguồn + PDF)
  figs/                  hình TikZ, biểu đồ (make_charts.py) và ảnh định tính thật
```

Comment trong code có nhắc tới các ghi chú thiết kế nội bộ (`SPEC`, `data.md`, `turing.md`,
`decoding.md`, `training.md`, `notes/design/`) và thư mục `results/`; các file này không có trong repo.

## Cài đặt

1. **Môi trường Python.** Thí nghiệm chạy với Python 3.12, torch 2.10.0 + cu128, torchvision 0.25.0,
   transformers 4.57.1, peft 0.21.2 (lock file: `env/requirements-lock-coder-2474802010304.txt`).
   `env/setup_venv.sh` tạo venv Python 3.11 trong `.venv` theo từng bước (`base`, `torch`, `post`),
   hoặc venv Python 3.12 hoàn toàn offline từ wheel tải sẵn với `offline312`.
2. `source env/fitlab.env`: đặt `SHARED` (thư mục repo), `LA_MODEL_DIR`, `DATA_DIR`, `HF_HOME`, bật
   chế độ offline của Hugging Face, kích hoạt venv và thêm `src/` vào `PYTHONPATH`.
3. **Trọng số:** `bash scripts/download_weights.sh "$LA_MODEL_DIR"` (hoặc tải
   `nvidia/LocateAnything-3B` từ Hugging Face vào `models/`). Nên truyền đường dẫn đích vì đường dẫn
   mặc định là của máy FITLAB.
4. **Dữ liệu** (vào `$DATA_DIR`): ảnh đánh giá `bash scripts/download_data.sh`, RefCOCOg
   `bash scripts/download_refcocog.sh`, dữ liệu train chính thức `bash scripts/download_train_data.sh`;
   sau đó kiểm tra bằng `python scripts/check_data.py`. Chi tiết: `env/MAC_DOWNLOAD_DATA.md`.

**Lưu ý với GPU Turing:** không dùng bfloat16, flash-attn, `la_flash` hay MagiAttention. Nạp mô hình
bằng `torch.float16` và SDPA của PyTorch (`la.turing` tự áp dụng các bản vá).

## Lệnh thường dùng

```bash
source env/fitlab.env
python scripts/smoke_test.py --config configs/smoke.yaml           # P0: so bản fp16 với fp32
python scripts/eval.py --config configs/p1_bal.yaml --estimate     # ước lượng thời gian / VRAM
bash scripts/run_eval.sh configs/p1_bal.yaml                       # đánh giá trong tmux (chờ VRAM, resume được)
python scripts/score.py --run-dir RUN_DIR                          # chấm điểm lại một run
python scripts/aggregate.py --runs RUN_DIR [...] --out results/NAME.md   # tổng hợp bảng kết quả
python scripts/train.py --config configs/c2_v2.yaml --estimate     # ước lượng huấn luyện
bash scripts/run_c2_chain.sh                                       # chuỗi C2: nhãn giả, huấn luyện, chọn, đánh giá
python scripts/c5_analyze.py --runs RUN_DIR [...]                  # phân tích lỗi C5 (CPU)
python scripts/demo_server.py --port 8780                          # demo web
```

Hình trong báo cáo: `python docs/figs/make_charts.py` vẽ lại các biểu đồ PDF (số liệu đã nhúng sẵn
trong script); `PYTHONPATH=src python docs/figs/make_qual_small.py docs/figs/real/qual_small.png`
vẽ lại Hình 1 và cần kết quả chạy P1, C2 v2 trong `runs/`.

## Giấy phép

Mã nguồn trong repo: dùng cho nghiên cứu. Trọng số và mã mô hình LocateAnything-3B thuộc giấy phép
của NVIDIA (chỉ nghiên cứu phi thương mại) và không được phân phối lại ở đây.

Nhóm cảm ơn Trường Đại học Văn Lang đã cung cấp hạ tầng tính toán FITLAB.
