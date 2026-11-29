# Build the detailed report (IEEE template styles taken from the previous report docx).
import copy, re, subprocess, zipfile, os, sys
import docx
from docx.shared import Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
HINH = sys.argv[1]
OUT = sys.argv[2]
W_NS = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
M_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/math'

d = docx.Document(os.path.join(HERE, 'bc.docx'))
body = d.element.body
secs = d.sections
SECT_FIRST = copy.deepcopy(secs[0]._sectPr)
SECT_TWO = copy.deepcopy(secs[3]._sectPr)
SECT_ONE = copy.deepcopy(secs[4]._sectPr)
TBLPR = copy.deepcopy(d.tables[2]._tbl.tblPr)
for s in secs:  # drop the template footer text (XXX-X-XXXX ... IEEE)
    for f in (s.footer, s.first_page_footer, s.even_page_footer):
        for p in f.paragraphs:
            for r in p.runs:
                r.text = ''
final_sect = body[-1]
for el in list(body)[:-1]:
    body.remove(el)
# the last section (references etc.) is two-column
for c in final_sect.findall(qn('w:cols')):
    final_sect.remove(c)
final_sect.append(copy.deepcopy(SECT_TWO.find(qn('w:cols'))))
for t in final_sect.findall(qn('w:type')):
    t.set(qn('w:val'), 'continuous')

# ---------------------------------------------------------------- citations
REFS = {
 'pix2seq': 'T. Chen, S. Saxena, L. Li, D. J. Fleet, and G. Hinton, “Pix2seq: A language modeling framework for object detection,” in Proc. ICLR, 2022.',
 'qwenvl': 'S. Bai, K. Chen, X. Liu et al., “Qwen2.5-VL technical report,” arXiv:2502.13923, 2025.',
 'rex': 'Q. Jiang, J. Huo, X. Chen, Y. Xiong, Z. Zeng, Y. Chen, T. Ren, J. Yu, and L. Zhang, “Detect anything via next point prediction,” arXiv:2510.12798, 2025.',
 'la': 'S. Wang, S. Liu, Y. Kuang, X. Wei, Y. Liu, Z. Li, Y. Man, G. Chen, A. Tao, G. Liu, J. Kautz, L. Zhang, and Z. Yu, “LocateAnything: Fast and high-quality vision-language grounding with parallel box decoding,” arXiv:2605.27365, 2026.',
 'medusa': 'T. Cai, Y. Li, Z. Geng, H. Peng, J. D. Lee, D. Chen, and T. Dao, “Medusa: Simple LLM inference acceleration framework with multiple decoding heads,” in Proc. ICML, 2024.',
 'mtp': 'F. Gloeckle, B. Y. Idrissi, B. Rozière, D. Lopez-Paz, and G. Synnaeve, “Better & faster large language models via multi-token prediction,” in Proc. ICML, 2024.',
 'kimi': 'Kimi Team, “Kimi-VL technical report,” arXiv:2504.07491, 2025.',
 'qwen': 'Qwen Team, “Qwen2.5 technical report,” arXiv:2412.15115, 2024.',
 'spec': 'Y. Leviathan, M. Kalman, and Y. Matias, “Fast inference from transformers via speculative decoding,” in Proc. ICML, 2023.',
 'hydra': 'Z. Ankner, R. Parthasarathy, A. Nrusimha, C. Rinard, J. Ragan-Kelley, and W. Brandon, “Hydra: Sequentially-dependent draft heads for Medusa decoding,” arXiv:2402.05109, 2024.',
 'maskpredict': 'M. Ghazvininejad, O. Levy, Y. Liu, and L. Zettlemoyer, “Mask-Predict: Parallel decoding of conditional masked language models,” in Proc. EMNLP-IJCNLP, 2019.',
 'kd': 'G. Hinton, O. Vinyals, and J. Dean, “Distilling the knowledge in a neural network,” arXiv:1503.02531, 2015.',
 'seqkd': 'Y. Kim and A. M. Rush, “Sequence-level knowledge distillation,” in Proc. EMNLP, 2016.',
 'cllm': 'S. Kou, L. Hu, Z. He, Z. Deng, and H. Zhang, “CLLMs: Consistency large language models,” in Proc. ICML, 2024.',
 'ground': 'Yu et al., “GroundAnything: Reconciling parallel decoding with precise visual grounding at flash speed,” arXiv:2609.39600, 2026.',
 'lora': 'E. J. Hu, Y. Shen, P. Wallis, Z. Allen-Zhu, Y. Li, S. Wang, L. Wang, and W. Chen, “LoRA: Low-rank adaptation of large language models,” in Proc. ICLR, 2022.',
 'ewc': 'J. Kirkpatrick, R. Pascanu, N. Rabinowitz et al., “Overcoming catastrophic forgetting in neural networks,” PNAS, vol. 114, no. 13, pp. 3521–3526, 2017.',
 'grpo': 'Z. Shao, P. Wang, Q. Zhu et al., “DeepSeekMath: Pushing the limits of mathematical reasoning in open language models,” arXiv:2402.03300, 2024.',
 'flash2': 'T. Dao, “FlashAttention-2: Faster attention with better parallelism and work partitioning,” in Proc. ICLR, 2024.',
 'magi': 'Sand AI, “MagiAttention: A distributed attention towards linear scalability for ultra-long context, heterogeneous mask training,” GitHub repository, 2025. [Online]. Available: https://github.com/SandAI-org/MagiAttention',
 'flash1': 'T. Dao, D. Y. Fu, S. Ermon, A. Rudra, and C. Ré, “FlashAttention: Fast and memory-efficient exact attention with IO-awareness,” in Proc. NeurIPS, 2022.',
 'amp': 'P. Micikevicius, S. Narang, J. Alben et al., “Mixed precision training,” in Proc. ICLR, 2018.',
 'pytorch': 'A. Paszke, S. Gross, F. Massa et al., “PyTorch: An imperative style, high-performance deep learning library,” in Proc. NeurIPS, 2019.',
 'card': 'NVIDIA, “LocateAnything-3B,” Hugging Face model card, May 2026. [Online]. Available: https://huggingface.co/nvidia/LocateAnything-3B',
 'hf': 'T. Wolf, L. Debut, V. Sanh et al., “Transformers: State-of-the-art natural language processing,” in Proc. EMNLP: System Demonstrations, 2020.',
 'sroie': 'Z. Huang, K. Chen, J. He et al., “ICDAR2019 competition on scanned receipt OCR and information extraction,” in Proc. ICDAR, 2019.',
 'hiertext': 'S. Long, S. Qin, D. Panteleev, A. Bissacco, Y. Fujii, and M. Raptis, “Towards end-to-end unified scene text detection and layout analysis,” in Proc. CVPR, 2022.',
 'doclaynet': 'B. Pfitzmann, C. Auer, M. Dolfi, A. S. Nassar, and P. Staar, “DocLayNet: A large human-annotated dataset for document-layout segmentation,” in Proc. KDD, 2022.',
 'coco': 'T.-Y. Lin, M. Maire, S. Belongie et al., “Microsoft COCO: Common objects in context,” in Proc. ECCV, 2014.',
 'refcocog': 'J. Mao, J. Huang, A. Toshev, O. Camburu, A. Yuille, and K. Murphy, “Generation and comprehension of unambiguous object descriptions,” in Proc. CVPR, 2016.',
 'umd': 'V. K. Nagaraja, V. I. Morariu, and L. S. Davis, “Modeling context between objects for referring expression understanding,” in Proc. ECCV, 2016.',
 'ckpt': 'T. Chen, B. Xu, C. Zhang, and C. Guestrin, “Training deep nets with sublinear memory cost,” arXiv:1604.06174, 2016.',
 'adamw': 'I. Loshchilov and F. Hutter, “Decoupled weight decay regularization,” in Proc. ICLR, 2019.',
 'sgdr': 'I. Loshchilov and F. Hutter, “SGDR: Stochastic gradient descent with warm restarts,” in Proc. ICLR, 2017.',
 'peft': 'S. Mangrulkar, S. Gugger, L. Debut, Y. Belkada, S. Paul, and B. Bossan, “PEFT: State-of-the-art parameter-efficient fine-tuning methods,” GitHub repository, 2022. [Online]. Available: https://github.com/huggingface/peft',
 'hungarian': 'H. W. Kuhn, “The Hungarian method for the assignment problem,” Naval Research Logistics Quarterly, vol. 2, no. 1–2, pp. 83–97, 1955.',
}
ORDER = []

def cite(m):
    keys = [k.strip().lstrip('@') for k in m.group(1).split(',')]
    out = []
    for k in keys:
        assert k in REFS, k
        if k not in ORDER:
            ORDER.append(k)
        out.append('[%d]' % (ORDER.index(k) + 1))
    return ', '.join(out)

def expand(text):
    return re.sub(r'\[(@[^\]]+)\]', cite, text)

# ---------------------------------------------------------------- helpers
STY = {st.name: st for st in d.styles}
_orig_add = d.add_paragraph
def _add(text='', style=None):
    if isinstance(style, str):
        style = STY[style]
    return _orig_add(text, style)
d.add_paragraph = _add
def runs(p, text):
    text = expand(text)
    for part in re.split(r'(\*\*[^*]+\*\*|\*[^*]+\*)', text):
        if not part:
            continue
        if part.startswith('**'):
            p.add_run(part[2:-2]).bold = True
        elif part.startswith('*'):
            p.add_run(part[1:-1]).italic = True
        else:
            p.add_run(part)
    return p

def para(text, style='Body Text'):
    return runs(d.add_paragraph(style=style), text)

def h1(t): d.add_paragraph(t, style='Heading 1')
def h2(t): d.add_paragraph(t, style='Heading 2')
def bullets(items):
    for it in items:
        para(it, 'bullet list')

def sect_break(tpl):
    p = d.add_paragraph()
    p._p.get_or_add_pPr().append(copy.deepcopy(tpl))

def wide_begin(): sect_break(SECT_TWO)   # ends the two-column section
def wide_end(): sect_break(SECT_ONE)     # ends the one-column section

EQS = []
def eq(latex):
    EQS.append(latex)
    n = len(EQS)
    p = d.add_paragraph(style='equation')
    p.add_run().add_tab()
    p._p.append(etree.fromstring('<m:oMath xmlns:m="%s">EQ%d</m:oMath>' % (M_NS, n)))
    p.add_run().add_tab()
    p.add_run('(%d)' % n)
    return n

def figure(path, caption, width):
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(path, width=Inches(width))
    para(caption, 'figure caption')

def table(title, header, rows, widths, foot=None, bold_cells=()):
    para(title, 'table head').paragraph_format.keep_with_next = True
    t = d.add_table(rows=len(rows) + 1, cols=len(header))
    tbl = t._tbl
    tbl.remove(tbl.tblPr)
    pr = copy.deepcopy(TBLPR)
    pr.find(qn('w:tblW')).set(qn('w:w'), str(sum(widths)))
    tbl.insert(0, pr)
    grid = tbl.find(qn('w:tblGrid'))
    for gc, w in zip(grid.findall(qn('w:gridCol')), widths):
        gc.set(qn('w:w'), str(w))
    for i, row in enumerate([header] + rows):
        for j, val in enumerate(row):
            c = t.cell(i, j)
            c.width = docx.shared.Twips(widths[j])
            p = c.paragraphs[0]
            p.style = STY['table col head' if i == 0 else 'table copy']
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if (j == 0 and i > 0) else WD_ALIGN_PARAGRAPH.CENTER
            r = runs(p, str(val))
            if (i, j) in bold_cells:
                for rr in p.runs:
                    rr.bold = True
    nrows = len(t.rows)
    for ri, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        trPr.append(etree.SubElement(trPr, qn('w:cantSplit')))
        if ri < nrows - 1:
            for c in row.cells:
                for cp in c.paragraphs:
                    cp.paragraph_format.keep_with_next = True
    if foot:
        para(foot, 'table footnote')
    else:
        d.add_paragraph()

# ================================================================= CONTENT

# ================================================================= CONTENT (reproduction report, 6 pages)
FIGDIR = os.path.join(HERE, 'fig')
TITLE = 'Tái hiện LocateAnything-3B trên một GPU Turing 24 GB: giải mã song song, giao thức đánh giá và chi phí'
para(TITLE, 'paper title')

AUTH = ['Nguyễn Thành Phong', 'Trần An Kỳ', 'Nguyễn Ngọc Hân', 'Nguyễn Hoàng Hải']
at = d.add_table(rows=1, cols=4)
for k, name in enumerate(AUTH):
    c = at.cell(0, k)
    c.width = Inches(1.75)
    p = c.paragraphs[0]
    p.style = STY['Author']
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(name)
    r.add_break()
    p.add_run('Trường Đại học Văn Lang').italic = True
at.alignment = 1
at.autofit = False
for gc in at._tbl.tblGrid.findall(qn('w:gridCol')):
    gc.set(qn('w:w'), '2520')
tw = at._tbl.tblPr.find(qn('w:tblW'))
if tw is None:
    tw = etree.SubElement(at._tbl.tblPr, qn('w:tblW'))
tw.set(qn('w:w'), '10080'); tw.set(qn('w:type'), 'dxa')
at._tbl.tblPr.append(etree.fromstring('<w:tblCellMar xmlns:w="%s"><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar>' % W_NS))
for c in at.rows[0].cells:
    c.width = docx.shared.Twips(2520)
    c.paragraphs[0].paragraph_format.space_after = docx.shared.Pt(14)
sect_break(SECT_FIRST)

H = lambda f: os.path.join(HINH, f)

p = d.add_paragraph(style='Abstract')
p.add_run('Tóm tắt—').italic = True
p.add_run(
 'LocateAnything-3B (NVIDIA, 2026) là mô hình thị giác-ngôn ngữ định vị đối tượng bằng giải mã box song song: mỗi box '
 '6 token được đoán trong một lượt forward (chế độ fast), có thể rơi về giải mã tự hồi quy khi lưỡng lự (hybrid) hoặc '
 'giải mã tự hồi quy hoàn toàn (slow). Bài báo gốc huấn luyện trên 256 GPU và đo trên H100 với bfloat16, '
 'FlashAttention và MagiAttention. Đồ án tái hiện phần suy luận và đánh giá của mô hình trên một Quadro RTX 6000 24 GB '
 '(Turing), một GPU thế hệ cũ, dùng chung và không hỗ trợ chính thức: chạy fp16 với SDPA của PyTorch, vá attention của '
 'bộ mã hóa ảnh, cắt lm_head và chia sẻ bảng RoPE để đỉnh VRAM còn 7.4 GB (fp32: 14.7 GB). Trên tập con cân bằng 50 ảnh '
 'của SROIE, HierText, DocLayNet, Dense200 và COCO với 3 chế độ × (3 seed + greedy), tổng cộng 3000 lượt sinh, 12 trên 12 '
 'cặp (tập, chế độ) so sánh được nằm trong ±1.7 điểm F1@mIoU so với Bảng 12 của bài báo, và xu hướng chính được tái '
 'hiện: trên OCR hybrid gần như trùng fast và thua slow 14–28 điểm, trên tài liệu và cảnh dày đặc hybrid lấy lại '
 '90–99% khoảng cách. Đồ án đo tốc độ, bộ nhớ và chi phí (khoảng 54 giờ GPU cho toàn bộ đánh giá), phân tích lỗi theo '
 'ảnh, chỉ ra một sai lệch lớn do cách lấy tập con, và ghi lại các điểm mã phát hành khác mô tả trong bài báo.')
p = d.add_paragraph(style='Keywords')
p.add_run('Từ khóa—').italic = True
p.add_run('tái hiện, định vị thị giác, giải mã song song, multi-token prediction, GPU chi phí thấp, fp16, đánh giá')

# ----------------------------------------------------------------- I
h1('Giới thiệu')
para('Các mô hình thị giác-ngôn ngữ (VLM) định vị đối tượng bằng cách sinh tọa độ dưới dạng token [@pix2seq,@qwenvl,@rex]. '
     'Cách làm này thống nhất phát hiện, đọc chữ, phân tích bố cục và định vị theo câu mô tả, nhưng chậm khi ảnh có hàng '
     'trăm đối tượng vì số lượt forward tỉ lệ với số token đầu ra. LocateAnything [@la] đề xuất *Parallel Box Decoding*: '
     'mỗi box là một khối 6 token được đoán trong một lượt forward nhờ multi-token prediction (MTP) [@medusa,@mtp], đạt '
     '15.3 box/giây trên H100 so với 4.3 của giải mã tự hồi quy.')
para('Kết quả của bài báo được đo trên phần cứng đắt tiền: huấn luyện trên 64–256 GPU, suy luận trên H100 80 GB với '
     'bfloat16, FlashAttention-2 [@flash2] và MagiAttention [@magi]. Thẻ mô hình [@card] chỉ hỗ trợ chính thức kiến trúc '
     'Ampere trở lên. Đề tài của nhóm là **tái hiện mô hình trên một GPU chi phí thấp hơn**: một Quadro RTX 6000 24 GB '
     '(Turing, 2018), không có bfloat16, không chạy được FlashAttention-2 và dùng chung với người khác. Câu hỏi đặt ra là: '
     '(Q1) chạy được mô hình gốc trên GPU này mà không làm thay đổi kết quả hay không; (Q2) các con số và xu hướng của Bảng '
     '12 có tái hiện được không; (Q3) chi phí về thời gian, bộ nhớ và tốc độ là bao nhiêu. Đóng góp gồm:')
bullets([
 'một bộ vá runtime cho Turing (fp16, SDPA, attention ViT theo từng ảnh, cắt lm_head, RoPE dùng chung, offload) được kiểm '
 'chứng so với fp32, không sửa trọng số;',
 'một giao thức đánh giá có kiểm soát seed, tập con cân bằng và bộ tính điểm theo mã đánh giá của Rex-Omni, có hơn 700 '
 'kiểm thử đơn vị;',
 'kết quả tái hiện cho 5 bộ dữ liệu × 3 chế độ, kèm đường F1 theo ngưỡng IoU, tốc độ, bộ nhớ, chi phí và phân tích lỗi;',
 'các bài học tái hiện: sai lệch do lấy tập con, ngưỡng hybrid trong mã khác bài báo, và vì sao hybrid không giúp OCR.',
])

# ----------------------------------------------------------------- II
h1('Mô hình LocateAnything-3B')
para('Ảnh ở độ phân giải gốc được mã hóa bởi MoonViT [@kimi], chiếu bằng MLP sang không gian nhúng của bộ giải mã Qwen2.5 '
     '[@qwen] (Hình 1). Đầu ra là chuỗi <ref>nhãn</ref><box><x1><y1><x2><y2></box>, nhiều nhãn nối bằng </c>; tọa độ chuẩn '
     'hóa về [0, 1000] và mỗi giá trị là một token (một *bin*). Mô hình được huấn luyện đồng thời next-token prediction '
     '(NTP) và MTP trong một lượt forward với mặt nạ attention kép.')
para('**Slow** sinh một token mỗi lượt. **Fast** đưa vào cửa sổ [t, M, M, M, M, M] với M là token mặt nạ và đọc ra 6 token '
     'trong một lượt; bốn tọa độ của một box được đoán độc lập về điều kiện. **Hybrid** chạy như fast nhưng giải mã lại '
     'khối box thứ k bằng NTP khi khối sai cú pháp hoặc khi (1) đúng:')
eq(r'f_{k} = \mathbf{1}\left\lbrack p_{k} < \tau_{p} \land \Delta_{k} > \tau_{\Delta} \right\rbrack')
para('trong đó pₖ là xác suất của tọa độ đứng đầu và Δₖ là độ trải (theo bin) của các tọa độ xác suất cao. Bài báo ghi '
     'τₚ = 0.7, τ_Δ = 80; mã phát hành dùng τₚ = 0.9, τ_Δ = 60 (dòng 0.7/80 bị chú thích bỏ). Đồ án dùng đúng mã phát '
     'hành. Lưu ý (1) chỉ áp dụng cho khối box: khối văn bản (<ref>…) không bao giờ được kiểm tra lại.')
# ----------------------------------------------------------------- III
h1('Thiết lập thực nghiệm')
h2('Phần cứng và phần mềm')
para('Máy thực nghiệm là một container trên FITLAB-02: 1× Quadro RTX 6000 24 GB (Turing sm_75, driver 595.91, CUDA tối đa '
     '13.2), 40 nhân CPU, 188 GB RAM, Ubuntu 24.04, Python 3.12.3, PyTorch [@pytorch] 2.10.0+cu128, cuDNN 9.10, '
     'Transformers [@hf] 4.57.1. Trọng số (7.66 GB, kiểm tra sha256) và dữ liệu nằm trên ổ mạng NFS; nạp mô hình mất '
     '15–80 giây. GPU dùng chung với một container khác thường chiếm 9–22 GB ở 100% tải, nên mọi job phải chờ đủ VRAM '
     'trống. Bảng I so sánh thiết lập với bài báo.')
h2('Chuyển mô hình sang Turing')
para('Mã gốc mặc định bf16 và MagiAttention, đều cần Ampere trở lên. Đồ án không sửa thư mục trọng số; mọi thay đổi là '
     'monkeypatch nạp lúc chạy và gỡ được (Bảng II). Bản vá quan trọng nhất là attention của ViT: mã gốc tạo mặt nạ dày '
     '[1, N, N] cho cả lô ảnh, buộc SDPA chạy nhánh math ở fp32 [16, N, N] và tràn bộ nhớ khi cạnh ảnh vượt khoảng 1600 '
     'px; đồ án tính SDPA 4 chiều riêng cho từng ảnh, không cần mặt nạ, cho kết quả chính xác như cũ. Khi GPU không còn '
     'đủ chỗ, bộ nạp đặt một phần lớp giải mã trên RAM ghim và chuyển lên GPU khi cần (offload): kết quả số học giống hệt '
     'nhưng chậm 4–15 lần.')
table('Thiết lập của bài báo và của đồ án',
      ['Hạng mục', 'Bài báo [@la]', 'Đồ án'],
      [['GPU suy luận', 'H100 80 GB', 'RTX 6000 24 GB (dùng chung)'],
       ['Kiểu số', 'bfloat16', 'float16'],
       ['Attention', 'Flash / Magi', 'SDPA PyTorch (vá)'],
       ['Tập đánh giá', 'toàn bộ', '50 ảnh/tập (bal)'],
       ['Lượt chạy', 'không nêu', '3 seed + greedy'],
       ['Độ phân giải', 'gốc; COCO 840', 'như bài báo'],
       ['Lấy mẫu', 'T 0.7, top-p 0.9', 'như bài báo'],
       ['Phạt lặp; max token', '1.1; 8192', 'như bài báo'],
       ['Metric', 'F1@mIoU', 'F1@mIoU (LA-eval)']],
      [1150, 1250, 1950])

figure(H('r1_pipeline.png'),
       'Luồng tái hiện: trọng số gốc giữ nguyên, các bản vá (viền xanh) chỉ thay cách tính trên Turing; ba chế độ giải mã '
       'dùng chung một mô hình và cùng bộ tính điểm.', 3.3)
table('Các bản vá runtime',
      ['Bản vá', 'Thay đổi', 'Lý do / hiệu quả'],
      [['fp16', 'bf16 → fp16', 'Turing không có bf16'],
       ['ViT SDPA', 'mặt nạ dày → SDPA từng ảnh', 'tránh OOM ảnh lớn'],
       ['lm_head', 'chỉ tính 6 hàng cuối', 'generate chỉ đọc 6 logit'],
       ['RoPE', '36 bảng → 1 bảng', 'tiết kiệm ~0.6 GB'],
       ['Offload', 'k lớp giải mã trên RAM', 'chạy khi GPU bận']],
      [800, 1700, 1850])

h2('Dữ liệu và tập con đánh giá')
para('Dữ liệu đánh giá lấy từ gói Rex-Omni-EvalData [@rex] mà bài báo dùng, kèm COCO val2017 [@coco]: SROIE [@sroie] '
     '(hóa đơn), HierText [@hiertext] (chữ trong ảnh), DocLayNet [@doclaynet] (bố cục tài liệu), Dense200 (cảnh dày đặc) '
     'và COCO. Prompt dùng đúng template trong README; COCO và DocLayNet liệt kê các nhãn có trong ảnh như mã đánh giá của '
     'Rex-Omni. Chạy toàn bộ năm tập với 3 chế độ × 4 lượt cần 164 580 lượt sinh, ước tính khoảng 101 giờ trên GPU rảnh. '
     'Đồ án vì vậy dùng tập con **bal**: 50 ảnh mỗi tập, lấy theo tầng số box bằng băm cố định, cùng ảnh cho mọi chế độ '
     '(Bảng III).')
table('Tập đánh giá',
      ['Tập', 'Tác vụ', 'Toàn bộ', 'bal', 'GT/ảnh (min–max)'],
      [['SROIE', 'OCR dòng', '360', '50', '52.6 (28–106)'],
       ['HierText', 'OCR dòng', '1723', '50', '44.4 (2–145)'],
       ['DocLayNet', 'bố cục', '6480', '50', '16.0 (2–47)'],
       ['Dense200', 'phát hiện', '200', '50', '92.2 (7–398)'],
       ['COCO', 'phát hiện', '4952', '50', '6.7 (1–20)']],
      [900, 900, 750, 450, 1350])

h2('Giao thức sinh và đo')
para('Mỗi cấu hình chạy 3 seed lấy mẫu (0, 1, 2; nhiệt độ 0.7, top-p 0.9, phạt lặp 1.1, tối đa 8192 token) và một lượt '
     'greedy làm mốc tất định. Mã phát hành bỏ qua do_sample, nên greedy được cài bằng nhiệt độ 0. Mỗi box dự đoán được '
     'ghép với box nhãn bằng IoU (2):')
eq(r'\mathrm{IoU}(b,g) = \frac{|b \cap g|}{|b \cup g|}')
para('Tại ngưỡng t, P(t) và R(t) là precision và recall sau khi ghép một-một theo điểm tin cậy như FastEvaluate của '
     'Rex-Omni; F1 được tính theo từng nhãn rồi lấy trung bình (3), và F1@mIoU là trung bình trên 10 ngưỡng (4):')
eq(r'F_{1}(t) = \frac{2P(t)R(t)}{P(t) + R(t)}')
eq(r'F_{1}@\mathrm{mIoU} = \frac{1}{10}\sum_{t \in \{ 0.5,0.55,\ldots,0.95\}}F_{1}(t)')
para('Với OCR, nhãn của box là đoạn chữ, nên một box đúng vị trí nhưng đọc sai chữ vẫn bị tính sai. Bộ tính điểm được viết '
     'lại theo mã của Rex-Omni và có kiểm thử đơn vị, kể cả trường hợp điểm tin cậy bằng nhau (khi đó thứ tự ảnh phải theo '
     'đúng tệp nhãn gốc). Tốc độ đo bằng thời gian sinh mỗi ảnh và hệ số tăng tốc so với slow trên cùng máy (5); ngoài ra '
     'ghi số token mỗi lượt forward, tỉ lệ fallback của hybrid, đỉnh VRAM và số lượt sinh chạm giới hạn 8192 token (lặp).')
eq(r'S_{m} = {\bar{t}}_{\mathrm{slow}}/{\bar{t}}_{m},\quad m \in \{\mathrm{fast},\mathrm{hybrid}\}')

h2('Kiểm tra trước khi chạy (smoke test)')
para('Trước khi đánh giá, 5 ảnh (một ảnh mỗi tập) được chạy cả 3 chế độ ở fp16 và fp32 với greedy (Bảng IV). 9/15 lượt '
     'cho chuỗi token giống hệt; các lượt còn lại lệch ở một bin tọa độ gần hòa rồi rẽ nhánh, nhưng số box bằng nhau ở '
     '15/15 lượt và 99.4% cặp box có IoU ≥ 0.95. Kích hoạt lớn nhất trong mạng là 7440, xa giới hạn 65 504 của fp16, không '
     'có giá trị NaN hay vô cực. Kết luận: fp16 dùng được trên Turing, không cần giữ lớp nào ở fp32.')
table('Smoke test fp16 so với fp32 (greedy, 5 ảnh × 3 chế độ)',
      ['Chỉ số', 'Giá trị'],
      [['Chuỗi token giống hệt', '9/15'],
       ['Số box bằng nhau', '15/15 (326 box)'],
       ['Cặp box IoU ≥ 0.95', '99.4%'],
       ['|kích hoạt| lớn nhất', '7440 (0 NaN/Inf)'],
       ['VRAM sau khi nạp', '6.7 GB'],
       ['Đỉnh fp16 vá / chưa vá / fp32', '7.4 / 10.2 / 14.7 GB']],
      [2300, 2050])

# ----------------------------------------------------------------- IV
h1('Kết quả tái hiện')
h2('Độ chính xác so với Bảng 12')
para('Bảng V và Hình 2 đặt kết quả trên tập bal cạnh Bảng 12 của bài báo. Với bốn tập SROIE, HierText, DocLayNet và '
     'Dense200, cả 12 cặp (tập, chế độ) nằm trong ±1.7 điểm F1@mIoU (Hình 3); chênh lệch trung bình tuyệt đối là 0.9 '
     'điểm, nhỏ hơn hoặc ngang độ lệch chuẩn giữa các seed. Lớn nhất là DocLayNet slow (78.7 so với 80.4), có thể do 50 '
     'ảnh chỉ là 0.8% tập gốc. COCO cao hơn bài báo khoảng 22 điểm ở cả ba chế độ: bài báo chạy toàn bộ 4952 ảnh, còn tập '
     'bal có trung bình 6.7 đối tượng mỗi ảnh và F1 tính theo nhãn có trong ảnh, nên giá trị tuyệt đối không so được; thứ '
     'tự giữa các chế độ (gần như bằng nhau) vẫn khớp.')
table('F1@mIoU (×100) trên tập bal và theo Bảng 12',
      ['Tập', 'Chế độ', 'Tái hiện', 'Greedy', 'Bài báo'],
      [['SROIE', 'fast', '38.1 ± 1.5', '35.2', '38.8'], ['', 'hybrid', '38.0 ± 1.7', '35.7', '39.3'],
       ['', 'slow', '65.9 ± 0.6', '66.2', '64.4'],
       ['HierText', 'fast', '29.5 ± 0.5', '29.6', '28.8'], ['', 'hybrid', '29.7 ± 1.0', '30.4', '29.1'],
       ['', 'slow', '43.9 ± 1.2', '46.6', '43.2'],
       ['DocLayNet', 'fast', '67.1 ± 0.3', '68.8', '67.2'], ['', 'hybrid', '77.5 ± 0.3', '79.1', '77.7'],
       ['', 'slow', '78.7 ± 0.3', '79.5', '80.4'],
       ['Dense200', 'fast', '47.9 ± 0.0', '47.8', '46.8'], ['', 'hybrid', '62.2 ± 0.9', '61.3', '61.3'],
       ['', 'slow', '62.3 ± 1.9', '65.4', '61.5'],
       ['COCO*', 'fast', '77.7 ± 0.0', '77.3', '52.2'], ['', 'hybrid', '77.2 ± 0.4', '77.2', '54.7'],
       ['', 'slow', '76.7 ± 0.5', '77.4', '55.1']],
      [900, 750, 1050, 800, 850],
      foot='Trung bình ± độ lệch chuẩn của 3 seed. *50 ảnh, bài báo dùng toàn bộ val2017: không so trực tiếp.')
figure(H('r2_vs_paper.png'),
       'F1@mIoU tái hiện (cột, thanh lỗi = độ lệch chuẩn 3 seed) và giá trị của bài báo (vạch đen).', 3.3)
figure(H('r3_parity.png'),
       '(a) Tái hiện so với bài báo trên bốn tập so sánh được; vùng xám là ±3 điểm. (b) Chênh lệch theo từng chế độ.', 3.3)
para('Xu hướng chính của bài báo được tái hiện đầy đủ: trên hai tập OCR, hybrid gần như trùng fast và thua slow 14–28 '
     'điểm; trên DocLayNet và Dense200, hybrid gần bằng slow trong khi fast thua 11–14 điểm; trên COCO ba chế độ tương '
     'đương. Fast trên Dense200 và COCO có độ lệch chuẩn 0.0 giữa các seed vì mã fast lấy argmax cho từng tọa độ thay vì '
     'lấy mẫu.')

h2('Theo ngưỡng IoU')
para('Hình 4 cho thấy khoảng cách giữa các chế độ gần như không đổi theo ngưỡng IoU: trên SROIE, slow hơn fast khoảng 35 '
     'điểm ở IoU 0.5 và vẫn hơn khi ngưỡng tăng tới 0.85. Điều này nghĩa là fast thua vì sinh sai *tập* box chứ không vì '
     'tọa độ kém chính xác hơn vài bin. Ở IoU 0.95 mọi chế độ đều thấp trên OCR (4–8 điểm, Bảng VI) vì một bin tương ứng '
     '0.5–1.6 pixel, gần sai số gán nhãn.')
figure(H('r4_iou_curves.png'), 'F1 theo ngưỡng IoU trên tập bal (trung bình 3 seed).', 3.3)
table('F1@0.5 / F1@0.95 (×100, trung bình 3 seed)',
      ['Tập', 'fast', 'hybrid', 'slow'],
      [['SROIE', '48.8 / 4.0', '48.8 / 3.9', '83.3 / 7.5'],
       ['HierText', '39.2 / 4.4', '39.4 / 4.2', '58.1 / 6.1'],
       ['DocLayNet', '78.5 / 34.9', '90.1 / 40.2', '91.4 / 41.4'],
       ['Dense200', '56.8 / 22.4', '76.4 / 26.6', '77.1 / 25.6'],
       ['COCO', '88.8 / 60.5', '89.4 / 57.8', '87.6 / 58.5']],
      [1000, 1100, 1100, 1150])

h2('Vì sao hybrid không giúp OCR')
para('Gọi ρ là tỉ lệ khoảng cách fast→slow mà hybrid lấy lại được (6):')
eq(r'\rho = \frac{F_{1}^{\mathrm{hybrid}} - F_{1}^{\mathrm{fast}}}{F_{1}^{\mathrm{slow}} - F_{1}^{\mathrm{fast}}}')
para('Hình 5 và Bảng VII cho thấy ρ ≈ 99% trên Dense200 và 90% trên DocLayNet, nơi 25–27% khối rơi về AR, nhưng ρ ≈ 0 '
     'trên SROIE và HierText, nơi chỉ 5–6% khối rơi về AR. Đọc mã cho lời giải thích: quy tắc (1) chỉ xét khối box, còn '
     'khối văn bản luôn được chấp nhận (3620/3620 khối <ref> của hybrid trên HierText, seed 0). Trên OCR, lỗi của fast nằm chủ yếu ở chữ bị '
     'đọc sai, box lặp và box trên nền, mà fast sinh ra một cách tự tin, nên hybrid không có cơ hội can thiệp. Đây là cơ '
     'chế đứng sau con số "hybrid ≈ fast trên OCR" của bài báo.')
table('Hành vi giải mã (sampled, trung bình 3 seed)',
      ['Tập', 'Fallback %', 'Token/forward f / h', 'Lặp f / h / s'],
      [['SROIE', '6.3', '4.75 / 4.28', '6 / 7 / 0'],
       ['HierText', '5.3', '4.64 / 4.08', '12 / 7 / 1'],
       ['DocLayNet', '24.8', '5.19 / 2.95', '1 / 0 / 0'],
       ['Dense200', '27.2', '5.90 / 3.08', '4 / 0 / 0'],
       ['COCO', '18.4', '4.70 / 3.42', '0 / 0 / 0']],
      [1000, 900, 1350, 1100],
      foot='Lặp: số lượt sinh (trên 200 mỗi tập và chế độ) chạm giới hạn 8192 token; f/h/s = fast/hybrid/slow.')

para('Bảng VII cũng cho thấy một hệ quả phụ: fast và hybrid đôi khi lặp lại một đoạn chữ hoặc một box cho tới giới hạn '
     '8192 token (19 lượt trên HierText, 13 trên SROIE), trong khi slow gần như không lặp. Mỗi lượt lặp tốn khoảng 25 '
     'giây và sinh hàng trăm box thừa, kéo precision xuống; hybrid không chặn được vì vòng lặp nằm trong khối văn bản. '
     'Trên DocLayNet và Dense200, số token mỗi lượt forward của hybrid giảm còn khoảng 3, tức hybrid đổi gần một nửa tốc '
     'độ của fast lấy độ chính xác của slow.')
figure(H('r6_fallback.png'),
       'Tỉ lệ khối rơi về AR của hybrid và phần khoảng cách fast→slow lấy lại được; kích thước điểm tỉ lệ với khoảng cách.',
       2.9)
h2('Tốc độ')
para('Số đo tốc độ lấy từ một lượt hiệu chỉnh riêng khi GPU rảnh, mô hình nằm trọn trên GPU (6 ảnh mỗi tập), vì các lượt '
     'đánh giá chính chạy khi GPU bị chia sẻ. Fast nhanh hơn slow 3.5–3.6 lần trên OCR, nơi chuỗi đầu ra dài, nhưng chỉ '
     '1.8 lần trên COCO (Bảng VIII, Hình 6), thấp hơn mức 3.6 lần của bài báo. Nguyên nhân là COCO có ít box, nên thời '
     'gian bị chi phối bởi bước mã hóa ảnh và prefill, phần không được tăng tốc. Hybrid chậm hơn fast vì mỗi khối rơi về '
     'AR tốn thêm tới 6 lượt forward; tỉ lệ token mỗi forward giảm từ 4.7–5.9 xuống 3–4.3. Thông lượng tuyệt đối trên COCO '
     'là 3.2 box/giây (fast), bằng khoảng 1/5 so với H100.')
table('Tốc độ khi GPU rảnh (thời gian/ảnh, box/giây)',
      ['Tập', 'fast', 'hybrid', 'slow', 'S fast / hybrid'],
      [['SROIE', '5.6 s, 5.9', '5.0 s, 6.5', '19.6 s, 1.7', '3.5× / 3.9×'],
       ['HierText', '3.4 s, 5.9', '3.6 s, 5.6', '12.3 s, 1.8', '3.6× / 3.4×'],
       ['DocLayNet', '0.8 s, 5.2', '1.0 s, 5.4', '2.0 s, 2.4', '2.6× / 2.0×'],
       ['Dense200', '3.5 s, 7.1', '3.7 s, 6.7', '8.5 s, 3.0', '2.5× / 2.3×'],
       ['COCO', '0.5 s, 3.2', '0.6 s, 2.8', '0.9 s, 1.8', '1.8× / 1.6×'],
       ['COCO [@la]', '15.3 BPS', '12.7 BPS', '4.3 BPS', '3.6× / 3.0×']],
      [950, 850, 850, 900, 800])
figure(H('r5_speed.png'),
       '(a) Tăng tốc so với slow trên cùng máy; vạch đen là tỉ lệ của bài báo trên COCO. (b) Số token sinh được mỗi lượt '
       'forward.', 3.3)

h2('Bộ nhớ và chi phí')
para('Sau khi nạp, mô hình fp16 chiếm 6.7 GB; đỉnh khi sinh là 7.0–7.6 GB và tăng gần tuyến tính theo số token thị giác '
     '(Hình 7b), chỉ thêm khoảng 0.15 GB cho mỗi nghìn token. Không có bản vá ViT, đỉnh lên 10.2 GB với ảnh COCO 1120×840 '
     'và tràn bộ nhớ với ảnh lớn; fp32 cần 14.7 GB. Khi GPU bận, offload 17/36 lớp giải mã giữ tiến trình ở khoảng 4.2 GB '
     'trên GPU. Như vậy mô hình chạy được trên GPU 12 GB, và trên GPU 8 GB nếu offload.')
figure(H('r7_vram.png'),
       '(a) Đỉnh VRAM theo cấu hình (ảnh COCO và Dense200 của smoke test). (b) Đỉnh VRAM theo số token thị giác, mô hình '
       'thường trú trên GPU rảnh.', 3.3)
para('Bảng IX và Hình 8 tóm tắt chi phí thời gian. Toàn bộ đánh giá gồm khoảng 5200 lượt sinh khác nhau, khoảng 54 giờ '
     'GPU, không có lỗi nào trong lượt sinh. Thời gian thực dài hơn nhiều: container bị reset nhiều lần, mỗi lần làm chết job đang chạy, và job '
     'phải chờ hàng giờ mới có đủ VRAM. Lần thử chạy toàn bộ tập (khoảng 101 giờ trên GPU rảnh) không bắt đầu được vì GPU '
     'luôn bị chiếm 18–22 GB; đây là lý do dùng tập bal. Để chịu được gián đoạn, mỗi lượt sinh được ghi ngay vào tệp và '
     'job có thể chạy tiếp từ chỗ dừng, kể cả từ một container khác.')
table('Chi phí các lượt chạy',
      ['Lượt chạy', 'Lượt sinh', 'Giờ GPU', 'Ghi chú'],
      [['Smoke test', '30', '0.1', 'fp16 + fp32'],
       ['P1 dev (a+b)', '4176', '50.8', 'phần lớn offload'],
       ['Hiệu chỉnh tốc độ', '180', '0.3', 'GPU rảnh'],
       ['P1 bal (chính)', '3000 (828 mới)', '2.4', '0 lỗi'],
       ['Tổng', '≈5200', '≈54', '']],
      [1300, 900, 800, 1350],
      foot='P1 bal dùng lại 2172 lượt sinh của P1 dev trên cùng ảnh; giờ GPU là tổng thời gian sinh của các lượt mới.')
figure(H('r9_timeline.png'),
       'Dòng thời gian các lượt chạy trên GPU dùng chung (17/10–30/10/2026); vạch cam là lúc job chết do reset.', 3.3)

h2('Sai lệch do cách lấy tập con')
para('Lượt chạy đầu (P1 dev) lấy 50 dòng đầu của tệp tập con dev. Tệp này được sắp theo tầng số box tăng dần, nên 50 ảnh '
     'đầu là các ảnh thưa nhất: COCO chỉ còn ảnh có 1–2 đối tượng (1.5 GT/ảnh so với 7.8 của dev) và F1@mIoU lên tới '
     '88.3–89.2, còn F1@0.95 của fast đạt 81.6 so với 19.3 của bài báo (Bảng X). Kiểm tra lại cho thấy không phải lỗi prompt hay '
     'metric. Tập bal sửa lỗi này bằng cách lấy hạn mức theo từng tầng. Trên OCR, ảnh thưa không dễ hơn nên sai lệch nhỏ và '
     'đổi dấu; các kết luận định tính không đổi. Bài học: với tập con nhỏ, cách lấy mẫu có thể làm lệch kết quả nhiều hơn '
     'mọi khác biệt phần cứng.')
table('COCO: 50 dòng đầu của dev và tập bal',
      ['Tập con', 'GT/ảnh', 'fast', 'hybrid', 'slow'],
      [['dev[:50]', '1.5', '88.6', '88.3', '89.2'],
       ['bal (50)', '6.7', '77.7', '77.2', '76.7'],
       ['Bài báo (4952)', '≈7.3', '52.2', '54.7', '55.1']],
      [1150, 700, 800, 800, 900])

h2('Phân tích theo ảnh và theo loại lỗi')
para('Hình 9 so F1@0.5 của từng ảnh giữa fast và slow (greedy). Phần lớn ảnh COCO và DocLayNet nằm gần đường chéo, nhưng '
     'nhiều ảnh SROIE, HierText và Dense200 có slow trên 80 điểm trong khi fast dưới 30: fast hỏng nặng trên một số ảnh '
     'chứ không kém đều trên mọi ảnh. Hybrid kéo các ảnh Dense200 và DocLayNet về đường chéo nhưng để nguyên các ảnh OCR. '
     'Phân loại box dự đoán (Hình 10) cho thấy trên OCR và Dense200 fast mất điểm chủ yếu vì box trên nền, box lặp gần nhau '
     'và đối tượng bị bỏ sót; box ghép tọa độ của hai đối tượng chỉ chiếm 2–3%. Hình 11 minh họa: trên hóa đơn fast dừng '
     'sau 3 box, trên kệ hàng fast chỉ sinh 4/46 box, trong khi slow tìm gần đủ.')
figure(H('r8_perimage.png'), 'F1@0.5 từng ảnh (greedy): (a) fast và (b) hybrid so với slow.', 3.3)
figure(H('fig11_errors.png'),
       'Phân loại box dự đoán của fast và slow (tập dev, seed 0–2): đúng, trùng, ghép lai, lệch vị trí và trên nền.', 3.1)
figure(H('r10_qual.png'), 'Ví dụ trên tập bal (greedy): box đúng màu xanh, box sai hoặc thừa màu cam.', 3.3)

h2('Lấy mẫu so với greedy')
para('Bài báo không nêu số lượt chạy. Với đồ án, lượt greedy không phải lúc nào cũng tốt hơn lấy mẫu (Bảng V): slow greedy '
     'cao hơn trung bình lấy mẫu 2.7 điểm trên HierText và 3.1 trên Dense200, nhưng fast greedy thấp hơn 2.9 điểm trên '
     'SROIE vì 10% lượt sinh lặp tới giới hạn 8192 token (lấy mẫu: 0.7%). Độ lệch chuẩn giữa seed lên tới 1.9 điểm '
     '(Dense200 slow), cùng cỡ với chênh lệch so với bài báo; vì vậy một lượt chạy đơn lẻ không đủ để kết luận một cấu '
     'hình tái hiện được hay không.')

h2('Độ chính xác tọa độ của NTP và MTP')
para('Để kiểm tra trực tiếp chất lượng tọa độ, đồ án cho mô hình đọc lại 16 165 box nhãn trên ảnh train giữ lại '
     '(teacher forcing) và so tọa độ mà MTP đoán với tọa độ NTP đoán khi đã thấy các tọa độ trước của cùng box (Hình 12). '
     'NTP có 68% tọa độ lệch tối đa 1 bin so với 59% của MTP, mIoU 68.9 so với 64.1. Khi giữ bản nháp MTP và chấm lại '
     'trong cửa sổ ±8 bin bằng xác suất NTP, tỉ lệ chỉ tăng lên 60%: lỗi của MTP là những bước nhảy xa sang tọa độ của '
     'đối tượng khác (sai số trung bình 48 bin trên HierText so với 18 của NTP), không phải lệch vài bin. Điều này khớp '
     'với lập luận của bài báo rằng tọa độ trong một box phụ thuộc lẫn nhau và giải mã độc lập làm mất phụ thuộc đó.')
figure(H('fig12_ntp_mtp.png'),
       'Tỉ lệ tọa độ lệch tối đa 1 bin khi đọc lại box nhãn: MTP, MTP chấm lại ±8 bin bằng NTP, và NTP thấy tiền tố.', 3.1)

h2('Đối chiếu các khẳng định của bài báo')
table('Các khẳng định của bài báo và kết quả kiểm tra',
      ['Khẳng định', 'Kết quả tái hiện', 'Khớp'],
      [['Fast ≈ slow trên phát hiện', 'COCO: 77.7 / 76.7', 'có'],
       ['Fast thua xa slow trên OCR', 'SROIE −27.8, HierText −14.4', 'có'],
       ['Hybrid ≈ slow trên bố cục, cảnh dày', 'ρ = 90% và 99%', 'có'],
       ['Hybrid không giúp OCR', 'ρ ≈ 0, fallback 5–6%', 'có'],
       ['Fast nhanh 3.6× slow (COCO)', '1.8× COCO, 3.5–3.6× OCR', 'một phần'],
       ['15.3 box/giây (H100)', '3.2 box/giây (RTX 6000)', 'phần cứng'],
       ['Ngưỡng hybrid 0.7 / 80', 'mã dùng 0.9 / 60', 'không'],
       ['Giá trị F1@mIoU Bảng 12', '12/12 trong ±1.7 điểm', 'có']],
      [1550, 1900, 900],
      foot='ρ: phần khoảng cách fast→slow mà hybrid lấy lại, theo (6).')

h2('Định vị theo câu mô tả (RefCOCOg)')
para('Để kiểm tra một nhóm tác vụ khác, đồ án chạy 400 câu của RefCOCOg val (bản umd) [@refcocog,@umd], lọc các ảnh trùng '
     'với tập train. Mỗi câu có đúng một đối tượng nên đồ án báo Acc@0.5 và mIoU thay cho F1@mIoU. Xu hướng giống bài báo '
     '(fast 70.8, hybrid 73.4, slow 72.4): hybrid cao nhất, slow sát hybrid, fast thấp hơn 1–2 điểm (Bảng XII).')
table('RefCOCOg val, 400 câu (Acc@0.5 / mIoU, ×100)',
      ['Chế độ', 'Tái hiện', 'Bài báo F1@mIoU'],
      [['fast', '89.25 / 76.4', '70.8'], ['hybrid (3 seed)', '91.17 / 79.0', '73.4'], ['slow (greedy)', '90.50 / 78.7', '72.4']],
      [1350, 1500, 1500])

h2('Khác biệt giữa mã phát hành và bài báo')
bullets([
 'Ngưỡng hybrid trong mã là 0.9/60 bin, bài báo ghi 0.7/80; dòng 0.7/80 bị chú thích bỏ.',
 'Hàm decode_bbox_avg không lấy trung bình như tên gọi: mỗi tọa độ lấy argmax riêng, nên fast gần như tất định với box.',
 'Khối văn bản không bao giờ rơi về AR, giải thích hybrid ≈ fast trên OCR.',
 'generate bỏ qua do_sample; greedy phải đặt nhiệt độ 0. Phạt lặp áp lên cả token ảnh, prompt và mọi bin tọa độ đã sinh.',
])

h2('Mở rộng: tinh chỉnh LoRA trên cùng GPU')
para('Để kiểm tra GPU này có đủ cho huấn luyện nhẹ hay không, đồ án tinh chỉnh LoRA [@lora] r = 16 trên cả 7 phép chiếu của '
     '36 lớp, fp16, gradient checkpointing [@ckpt], lô 1 × tích lũy 16, với mặt nạ kép NTP+MTP viết lại bằng SDPA. Nhãn là '
     'câu trả lời slow của chính mô hình trên 1000 ảnh train (tự chưng cất, không cần nhãn người). Huấn luyện 2 epoch mất '
     'khoảng 5 giờ kể cả chờ VRAM, đỉnh khoảng 11 GB. F1@mIoU của fast trên tập bal tăng trên HierText (29.5 → 32.1), '
     'DocLayNet (67.1 → 71.6) và Dense200 (47.9 → 53.6), COCO giữ trong 1 điểm (Hình 13); kết quả mới đạt ở một seed '
     'huấn luyện.')
figure(H('fig8_c2v2.png'), 'F1@mIoU fast của mô hình gốc và sau tinh chỉnh LoRA (C2 v1, v2); vạch đen là slow gốc.', 3.1)

# ----------------------------------------------------------------- V
h1('Thảo luận và kết luận')
para('**Q1.** LocateAnything-3B chạy được trên GPU Turing 24 GB ở fp16 với các bản vá runtime, đỉnh VRAM 7.4 GB, khớp fp32 '
     'ở 99.4% box. **Q2.** Các con số của Bảng 12 được tái hiện trong ±1.7 điểm trên bốn tập so sánh được, và mọi xu hướng '
     'chính đều khớp; ngoài ra đồ án giải thích được vì sao hybrid không giúp OCR. **Q3.** Toàn bộ đánh giá tốn khoảng 54 '
     'giờ GPU; mỗi box chậm khoảng 5 lần so với H100, và tăng tốc của fast so với slow là 1.8–3.6 lần tùy độ dài đầu ra.')
para('**Hạn chế.** Đánh giá dùng 50 ảnh mỗi tập, nên chênh lệch dưới khoảng 1.5 điểm chưa đủ tin cậy; kết quả COCO không so '
     'trực tiếp được với bài báo. Số đo tốc độ lấy trên 6 ảnh mỗi tập. Đồ án chỉ tái hiện suy luận; huấn luyện lại từ đầu '
     '(256 GPU) và ablation chỉ dùng COCO của bài báo nằm ngoài khả năng của một GPU 24 GB.')
para('**Kết luận.** Kết quả của LocateAnything-3B tái hiện được trên một GPU thế hệ cũ, dùng chung, với chi phí khoảng 54 giờ '
     'GPU, miễn là xử lý đúng kiểu số, attention và cách lấy tập con. Hướng tiếp theo: chạy toàn bộ tập khi có GPU rảnh, '
     'đo tốc độ trên nhiều ảnh hơn, và cho hybrid kiểm tra lại cả khối văn bản để thu hẹp khoảng cách trên OCR.')

p = d.add_paragraph('Tài liệu tham khảo', style='Heading 5')
for k in ORDER:
    d.add_paragraph(REFS[k], style='references')
# ---------------------------------------------------------------- equations via pandoc
md = '\n\n'.join('$%s$' % e for e in EQS)
tmpmd = os.path.join(HERE, 'eqs.md'); tmpdx = os.path.join(HERE, 'eqs.docx')
open(tmpmd, 'w').write(md)
subprocess.run(['pandoc', tmpmd, '-o', tmpdx], check=True)
xml = zipfile.ZipFile(tmpdx).read('word/document.xml')
root = etree.fromstring(xml)
maths = root.findall('.//{%s}oMath' % M_NS)
assert len(maths) == len(EQS), (len(maths), len(EQS))
for i, ph in enumerate(body.iter('{%s}oMath' % M_NS)):
    pass
phs = [e for e in body.iter('{%s}oMath' % M_NS) if (e.text or '').startswith('EQ')]
for ph in phs:
    n = int(ph.text[2:])
    ph.addprevious(copy.deepcopy(maths[n - 1]))
    ph.getparent().remove(ph)

d.core_properties.author = 'Nguyễn Thành Phong, Trần An Kỳ, Nguyễn Ngọc Hân, Nguyễn Hoàng Hải'
d.core_properties.title = TITLE
d.save(OUT)
print('saved', OUT, 'eqs', len(EQS), 'refs', len(ORDER))
