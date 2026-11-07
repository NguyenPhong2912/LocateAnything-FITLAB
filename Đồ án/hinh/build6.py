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

# ================================================================= CONTENT (6-page version)
FIGDIR = os.path.join(HERE, 'fig')
para('Tự chưng cất và tinh chỉnh khối box cho giải mã song song trong mô hình định vị thị giác-ngôn ngữ LocateAnything-3B', 'paper title')

# Author block: one row, name + university only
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

p = d.add_paragraph(style='Abstract')
p.add_run('Tóm tắt—').italic = True
p.add_run(
 'LocateAnything-3B là mô hình thị giác-ngôn ngữ sinh box theo khối song song: ở chế độ fast, mỗi box gồm 6 token được '
 'đoán trong một lượt forward nhờ multi-token prediction (MTP), nhanh hơn chế độ tự hồi quy (slow) 2–4 lần nhưng thua '
 'slow rất xa trên hóa đơn, văn bản trong ảnh và tài liệu. Đồ án tái hiện mô hình trên GPU Turing 24 GB dùng chung, xây '
 'dựng bộ đánh giá ghép cặp có kiểm soát seed trên tập con cân bằng của năm bộ dữ liệu, và phân tích vì sao giải mã song '
 'song thua nặng nhất ở bố cục thẳng hàng. Khoảng cách chủ yếu đến từ box thừa trên nền, box lặp và đối tượng bị bỏ sót; '
 'box ghép lai giữa hai đối tượng chỉ chiếm dưới 1 điểm F1, và lỗi tọa độ của MTP là những bước nhảy xa chứ không phải '
 'lệch vài bin. Đồ án đề xuất tự chưng cất: dùng câu trả lời slow của chính mô hình làm nhãn để huấn luyện LoRA cho luồng '
 'MTP, không cần nhãn người. Phiên bản v1 gây vòng lặp và giảm điểm trên COCO; phiên bản v2, với nhãn giả cho cả ảnh tự '
 'nhiên và bộ chọn checkpoint chống quên, tăng F1@mIoU của fast trên HierText, DocLayNet và Dense200 lần lượt 2.6, 4.5 và '
 '5.7 điểm, thu hẹp khoảng cách fast-slow trên DocLayNet từ 12.4 xuống 8.3 điểm và giữ nguyên COCO, RefCOCOg, nhưng mới '
 'đạt ở một seed huấn luyện. Đồ án cũng báo cáo một kết quả âm có chẩn đoán cho head tọa độ phụ thuộc trên đặc trưng '
 'đóng băng, và đề xuất tinh chỉnh khối box có điều kiện theo bản nháp với LoRA có cổng.')
p = d.add_paragraph(style='Keywords')
p.add_run('Từ khóa—').italic = True
p.add_run('định vị thị giác, giải mã song song, multi-token prediction, tự chưng cất, LoRA, OCR, phân tích lỗi')

# ----------------------------------------------------------------- I
h1('Giới thiệu')
para('Các mô hình thị giác-ngôn ngữ (VLM) hiện nay định vị đối tượng bằng cách sinh tọa độ dưới dạng token và giải mã lần '
     'lượt [@pix2seq,@qwenvl,@rex]. Cách làm này thống nhất phát hiện, đọc chữ, định vị theo câu mô tả và trỏ điểm vào một '
     'giao diện sinh văn bản, nhưng chậm khi ảnh có hàng trăm đối tượng vì số lượt forward tỉ lệ với số token đầu ra. '
     'LocateAnything [@la] đề xuất *Parallel Box Decoding*: mỗi box là một khối 6 token (<box>, x1, y1, x2, y2, </box>) '
     'được đoán trong một lượt forward nhờ MTP [@medusa,@mtp]. Mô hình có ba chế độ: **fast** (MTP thuần), **slow** (tự '
     'hồi quy, next-token prediction, NTP) và **hybrid** (MTP, quay về NTP khi khối sai cú pháp hoặc tọa độ lưỡng lự).')
para('Bảng 12 của bài báo cho thấy fast gần bằng slow trên COCO (52.2 so với 55.1 F1@mIoU) nhưng thua rất xa trên văn bản '
     'thẳng hàng (SROIE 38.8 so với 64.4, HierText 28.8 so với 43.2), và hybrid, vốn được thiết kế để vá lỗi của fast, hầu '
     'như không giúp được (SROIE 39.3). Đồ án trả lời ba câu hỏi: (RQ1) vì sao giải mã song song thua nặng nhất ở bố cục '
     'thẳng hàng: do tọa độ lệch vài bin, do box ghép lai giữa hai đối tượng kề nhau, hay do sinh sai tập box; (RQ2) có thu '
     'hẹp được khoảng cách bằng huấn luyện nhẹ trên một GPU 24 GB, không có nhãn mới và không làm giảm điểm trên COCO, '
     'RefCOCOg hay không; (RQ3) sự phụ thuộc giữa bốn tọa độ của một box nên được mô hình hóa trong một head nhỏ hay bên '
     'trong mạng chính. Các đóng góp gồm:')
bullets([
 'tái hiện LocateAnything-3B trên GPU Turing (không có bfloat16, FlashAttention-2, MagiAttention) bằng fp16 và các bản vá '
 'attention, kèm giao thức đánh giá ghép cặp và tập con cân bằng;',
 'phân tích lỗi định lượng (C5): tách khoảng cách fast-slow theo loại lỗi và so độ chính xác tọa độ của NTP với MTP;',
 'tự chưng cất AR→song song (C2) không cần nhãn, có arm đối chứng nhãn thật; chẩn đoán hiện tượng quên ở v1 và cơ chế '
 'chọn checkpoint chống quên ở v2;',
 'head tọa độ phụ thuộc (C3, kết quả âm có chẩn đoán) và tinh chỉnh khối box có điều kiện theo bản nháp với LoRA có cổng '
 '(C3b).',
])

wide_begin()
figure(os.path.join(HINH, 'fig1_model.png'),
       'Kiến trúc LocateAnything-3B và ba chế độ giải mã. LoRA chỉ gắn vào bộ giải mã ngôn ngữ khi huấn luyện; trọng số gốc '
       'giữ nguyên.', 6.0)
wide_end()

# ----------------------------------------------------------------- II
h1('Công trình liên quan')
para('**Định vị bằng VLM.** Pix2seq [@pix2seq] biểu diễn phát hiện đối tượng như mô hình hóa ngôn ngữ với tọa độ lượng tử '
     'hóa thành token. Qwen2.5-VL [@qwenvl] và Rex-Omni [@rex] mở rộng sang nhiều tác vụ định vị, sinh tọa độ tuần tự; '
     'Rex-Omni còn công bố gói dữ liệu đánh giá mà đồ án sử dụng. LocateAnything [@la] huấn luyện đồng thời NTP và MTP bằng '
     'một mặt nạ attention kép.')
para('**Giải mã song song.** Medusa [@medusa] gắn thêm nhiều đầu dự đoán, MTP [@mtp] huấn luyện đoán nhiều token ngay từ '
     'đầu, speculative decoding [@spec] dùng mô hình nháp và kiểm tra bằng mô hình lớn. Điểm chung là các token trong một '
     'khối được đoán độc lập về điều kiện, nên dễ sinh tổ hợp không nhất quán khi phân phối có nhiều đỉnh. Hydra [@hydra] '
     'dùng các đầu nháp phụ thuộc tuần tự; Mask-Predict [@maskpredict] đoán lại các token kém tự tin. Hai ý tưởng này lần '
     'lượt là điểm xuất phát của C3 và C3b.')
para('**Chưng cất và tinh chỉnh.** Chưng cất mức chuỗi [@seqkd] cho mô hình trò học từ đầu ra của mô hình thầy; Medusa-2 '
     '[@medusa] và CLLM [@cllm] huấn luyện trên đầu ra do chính mô hình sinh. Ở đây thầy và trò là cùng một mạng, chỉ khác '
     'cách giải mã. LoRA [@lora] cho phép tinh chỉnh mô hình 3B trong 24 GB nhưng tinh chỉnh trên miền hẹp có nguy cơ quên '
     '[@ewc]. **Công trình gần nhất.** GroundAnything [@ground] chuyển một VLM định vị sang giải mã khuếch tán theo khối 32 '
     'token, huấn luyện lại nhiều giai đoạn với nhãn thật rồi học tăng cường, và vẫn ghi nhận khoảng cách lớn trên OCR '
     '(SROIE 43.6 so với 71.2). Đồ án giữ nguyên mô hình đã phát hành, chỉ thêm LoRA, dùng nhãn tự sinh trên ảnh không nhãn '
     'và đặt khối tinh chỉnh trùng đúng một box.')

# ----------------------------------------------------------------- III
h1('Mô hình gốc và môi trường')
h2('Mô hình và ba chế độ giải mã')
para('Ảnh ở độ phân giải gốc được mã hóa bởi MoonViT, chiếu bằng MLP sang không gian nhúng của Qwen2.5 (Hình 1). Đầu ra là '
     'chuỗi <ref>nhãn</ref><box>…</box>, nhiều nhãn nối bằng </c>; tọa độ chuẩn hóa về [0, 1000], mỗi giá trị là một '
     'token (một *bin*). Slow sinh một token mỗi lượt. Fast đưa vào cửa sổ [t, M, M, M, M, M] với M là token mặt nạ và đọc '
     'ra 6 token trong một lượt; attention trong cửa sổ là hai chiều, nhưng các token mặt nạ không mang thông tin nên bốn '
     'tọa độ được đoán độc lập. Hybrid giải mã lại khối k bằng NTP khi sai cú pháp hoặc khi (1) đúng:')
eq(r'f_{k} = \mathbf{1}\left\lbrack p_{k} < 0.7 \land \Delta_{k} > 80 \right\rbrack')
para('trong đó pₖ là xác suất của token tọa độ đứng đầu và Δₖ là độ trải (theo bin) của 5 tọa độ xác suất cao nhất: hybrid '
     'chỉ can thiệp khi mô hình vừa không tự tin vừa phân vân giữa các vị trí cách nhau hơn 80 bin. Mô hình gốc được huấn '
     'luyện đồng thời NTP và MTP trong một lượt forward với mặt nạ kép: phần NTP có mặt nạ nhân quả, mỗi cửa sổ MTP chỉ nhìn '
     'thấy tiền tố trước khối của nó.')
h2('Tái hiện trên GPU Turing dùng chung')
para('Máy thực nghiệm có một Quadro RTX 6000 24 GB (Turing, sm_75), 40 nhân CPU, 188 GB RAM, dùng chung với container khác '
     'thường chiếm 12–22 GB. Mã gốc dùng bf16, FlashAttention-2 [@flash2] và MagiAttention, đều yêu cầu Ampere trở lên; '
     'Turing không có Tensor Core bf16. Đồ án vì vậy chạy mô hình ở fp16 với SDPA của PyTorch, thay mặt nạ dày [1, N, N] của '
     'ViT (buộc SDPA dùng nhánh fp32 và tràn bộ nhớ với ảnh lớn) bằng SDPA theo từng ảnh, chỉ tính 6 hàng logit cuối khi '
     'giải mã, và viết lại mặt nạ kép NTP+MTP bằng SDPA để huấn luyện, có kiểm thử tương đương với mã gốc. Mọi thay đổi là '
     'monkeypatch, thư mục trọng số giữ nguyên. So với fp32, 99.7% cặp box có IoU ≥ 0.95; đỉnh VRAM suy luận 7–8 GB.')
bullets([
 '**Chờ và giữ VRAM:** job nạp trọng số sẵn vào RAM, chờ đủ bộ nhớ trống rồi chuyển lên GPU và giữ trước VRAM cần thiết.',
 '**Đẩy lớp xuống CPU** khi GPU bận (kết quả số học giống hệt); một tiến trình phụ dùng VRAM thừa để chạy đánh giá.',
 '**Chịu sự cố:** container bị khởi động lại ba lần và NFS mất kết nối một lần; job ghi kết quả nối tiếp, checkpoint trên ổ '
 'mạng, watchdog chạy lại chuỗi job, chỉ thử lại khi lỗi do thiếu VRAM.',
 '**Mã nguồn:** khoảng 16 nghìn dòng thư viện, 8 nghìn dòng script và 650 kiểm thử tự động chạy trên CPU.',
])

# ----------------------------------------------------------------- IV
h1('Dữ liệu và giao thức đánh giá')
para('Dữ liệu đánh giá lấy từ gói Rex-Omni-EvalData [@rex] (Bảng I): SROIE [@sroie], HierText [@hiertext], DocLayNet '
     '[@doclaynet], Dense200 và COCO val2017 [@coco]; thêm RefCOCOg [@refcocog] để kiểm tra định vị theo câu mô tả. Đồ án '
     'dùng tập con **bal**: 50 ảnh mỗi bộ, lấy mẫu phân tầng theo số box và băm cố định. Tập này ra đời sau khi phát hiện '
     'việc cắt 50 ảnh đầu của tập dev chỉ giữ các ảnh COCO có 1–2 đối tượng (1.5 so với 7.8 box/ảnh), làm F1 COCO cao hơn '
     'bài báo 35 điểm. Ảnh huấn luyện lấy từ tập train chính thức của SROIE, HierText, DocLayNet và COCO, loại mọi ảnh trùng '
     'tập đánh giá theo tên tệp và băm nội dung.')
table('Các tập dữ liệu đánh giá',
      ['Tập', 'Loại', 'Ảnh', 'Box/ảnh'],
      [['SROIE', 'Hóa đơn, dòng chữ', '50', '≈ 53'], ['HierText', 'Chữ trong cảnh', '50', '≈ 44'],
       ['DocLayNet', 'Bố cục tài liệu', '50', '≈ 16'], ['Dense200', 'Cảnh dày đặc', '50', '≈ 92'],
       ['COCO', 'Ảnh tự nhiên', '50', '≈ 7'], ['RefCOCOg', 'Định vị theo câu', '400 câu', '1']],
      [1100, 1700, 900, 1100])
para('Box dự đoán b khớp nhãn g khi IoU (2) vượt ngưỡng t, mỗi nhãn khớp một lần; từ số box khớp đúng TP, box thừa FP và '
     'nhãn bỏ sót FN tính P = TP/(TP+FP), R = TP/(TP+FN) và F1. Chỉ số chính là F1@mIoU (3), trung bình trên 10 ngưỡng, '
     'tính theo từng ảnh rồi lấy trung bình; RefCOCOg dùng Acc@0.5.')
eq(r'IoU(b,g) = \frac{|b \cap g|}{|b \cup g|}')
eq(r'F_{1}@mIoU = \frac{1}{10}\sum_{t \in \{ 0.50,\ldots,0.95\}}F_{1}@t')
para('Mỗi cấu hình chạy 3 seed lấy mẫu như bài báo (nhiệt độ 0.7, top-p 0.9, repetition penalty 1.1, tối đa 8192 token) và '
     'một lần greedy. Mọi so sánh đều **ghép cặp**: cùng ảnh, cùng seed, cùng máy, chỉ khác trọng số. Bài báo đo trên H100, '
     'bf16, toàn bộ tập nên chỉ so xu hướng. Yêu cầu bắt buộc: không giảm điểm trên COCO và RefCOCOg.')

# ----------------------------------------------------------------- V
h1('Phương pháp')
h2('Phân tích lỗi (C5)')
para('Mỗi box dự đoán được gán một loại theo thứ tự ưu tiên: **đúng** (IoU ≥ 0.5 với nhãn chưa ghép), **trùng** (khớp nhãn '
     'đã ghép), **ghép lai** (cặp x khớp một đối tượng, cặp y khớp đối tượng khác), **lệch vị trí** hoặc **nền** (không '
     'chạm nhãn nào); nhãn không được khớp là **bỏ sót**. Phần khoảng cách do một loại lỗi gây ra được ước lượng bằng cách '
     'thay tỉ lệ lỗi đó của fast bằng tỉ lệ của slow rồi tính lại F1@0.5. Ngoài ra, với 16 165 khối box held-out, đồ án so '
     'độ chính xác tọa độ của luồng MTP với luồng NTP (tọa độ thứ j thấy j−1 tọa độ thật trước nó) trong cùng một lượt '
     'forward teacher-forced; cột x1 là phép so sánh công bằng vì cả hai luồng đều không có tiền tố.')
h2('Tự chưng cất AR→song song (C2)')
para('Slow của chính mô hình tốt hơn fast nhiều trên OCR, nên câu trả lời slow greedy được dùng làm nhãn giả ŷ để dạy '
     'luồng MTP (Hình 2). Cách này không cần nhãn người và giữ đúng quy ước đầu ra của mô hình (thứ tự box, cách tách dòng). '
     'Nhãn giả trên 800 ảnh train (795 hợp lệ, 7.9 giờ GPU) đạt F1@mIoU 69.7/50.6/80.3 trên SROIE/HierText/DocLayNet, cao '
     'hơn fast gốc 13–31 điểm. Hàm mất mát cộng hai luồng; luồng MTP đoán cả 6 token của khối k chỉ từ các khối trước nó, '
     'đúng như lúc giải mã fast:')
eq(r'\mathcal{L} = \mathcal{L}_{ntp} + \mathcal{L}_{mtp}')
eq(r'\mathcal{L}_{mtp} = - \frac{1}{6K}\sum_{k = 1}^{K}\sum_{j = 1}^{6}\log p_{\theta}\left( \hat{y}_{k,j} \mid \hat{y}_{< k},I,q \right)')
para('LoRA chỉ học thêm phần hạng thấp cho mỗi ma trận chiếu, trọng số gốc đóng băng (Bảng II). Pool v1 gồm 1000 ảnh, '
     'trong đó 200 ảnh COCO dùng nhãn thật để chống quên. Arm đối chứng **nhãn thật** dùng nhãn của bộ dữ liệu trên đúng các '
     'ảnh đó, cùng lịch và seed, nên hiệu ứng của tự chưng cất là hiệu giữa hai arm.')
table('Cấu hình huấn luyện C2',
      ['Mục', 'Giá trị'],
      [['Pool v1', 'SROIE 266, HierText 267, DocLayNet 267, COCO 200 (nhãn thật)'],
       ['Pool v2', 'SROIE 217, HierText 217, DocLayNet 218, COCO 348 (nhãn giả)'],
       ['LoRA', 'r 16, α 32, dropout 0.05; q, k, v, o, gate, up, down'],
       ['Tối ưu', 'AdamW, lr 1e-4 cosine, warmup 5%, tích lũy 16, clip 1.0'],
       ['Chuỗi', '≤ 8192 token, ≤ 64 khối MTP, fp16, gradient checkpointing'],
       ['Lịch', 'v1: tối đa 8 epoch, dừng sớm; v2: 2 epoch'],
       ['Chi phí', 'Đỉnh 11.1 GB; 1.1–2.3 giờ/epoch trên GPU dùng chung']],
      [1100, 3800])
figure(os.path.join(HINH, 'fig2_c2.png'),
       'Quy trình C2: thầy là chính mô hình ở chế độ slow, trò là luồng MTP có LoRA; đánh giá ghép cặp với mô hình gốc và arm '
       'nhãn thật.', 3.3)
para('**Phiên bản v2.** Từ chẩn đoán ở Mục VI-C, v2 thay đổi ba điểm: (D1) dùng nhãn giả cho cả COCO và tăng COCO lên '
     'khoảng 35% pool, để luồng MTP học nhiều câu trả lời ngắn có kết thúc theo đúng thứ tự box của mô hình; (D2) chỉ huấn '
     'luyện 2 epoch vì v1 luôn tốt nhất ở các epoch đầu; (D3) chọn checkpoint bằng ảnh COCO held-out: loại epoch có lượt '
     'lặp nhiều hơn gốc hoặc F1 COCO thấp hơn gốc quá 1 điểm; nếu không epoch nào đạt, seed đó không được đánh giá. Quy tắc '
     'giữ nguyên cho mọi seed.')
h2('Head tọa độ phụ thuộc (C3) và tinh chỉnh khối box (C3b)')
para('C3 thêm một head nhỏ đoán tuần tự x1→y1→x2→y2, mỗi tọa độ thấy các tọa độ đã đoán trước nó, kèm hồi quy phần lệch '
     'dưới bin. Head được huấn luyện trên trạng thái ẩn đã trích của mô hình đóng băng (124 040 khối từ 5022 ảnh); bản v2 '
     'thêm cross-attention tới token ảnh và scheduled sampling. Khi C3 thất bại (Mục VI-E), C3b đưa sự phụ thuộc vào mạng '
     'chính theo kiểu Mask-Predict với đơn vị là một box (Hình 3): sau khi fast sinh bản nháp, một lượt forward bổ sung đưa '
     '[t, <box>, x1′, y1′, x2′, y2′] vào đúng các vị trí của khối với attention hai chiều, nên mỗi tọa độ thấy cả box nháp và '
     'đọc lại ảnh qua 36 lớp trước khi được đoán lại. Lượt này dùng lại KV cache của tiền tố và không ghi thêm vào cache. '
     'LoRA của C3b có cổng:')
eq(r'W(g) = W_{0} + g\,\frac{\alpha}{r}BA,\quad g \in \{0,1\}')
para('với g = 1 chỉ ở lượt tinh chỉnh, nên bản nháp, luồng tự hồi quy, khối chữ và KV cache giống mô hình gốc từng bit: '
     'slow và phần tự hồi quy của hybrid không thể bị giảm điểm. Bản nháp dùng để huấn luyện được tạo theo bốn cách (Bảng '
     'III); đích là nhãn giả của pool C2 v2, hàm mất mát là entropy chéo trên 6 hàng của cửa sổ.')
figure(os.path.join(FIGDIR, 'fig16_c3b_col.png'),
       'Cơ chế C3b: lượt ① là lượt nháp MTP của mô hình gốc; lượt ② đưa bản nháp vào lại đúng các vị trí của khối để đoán '
       'lại bốn tọa độ. LoRA chỉ bật ở lượt ②.', 3.1)
table('Cách tạo bản nháp khi huấn luyện C3b',
      ['Kiểu', 'Tỉ lệ', 'Bản nháp đầu vào'],
      [['self', '0.40', 'Bản nháp MTP thật của mô hình gốc'],
       ['jump', '0.25', '1–2 tọa độ chép từ box lân cận (box ghép lai)'],
       ['clean', '0.20', 'Tọa độ đúng (học giữ bản nháp tốt)'],
       ['jitter', '0.15', 'Lệch ngẫu nhiên 1–8 bin']],
      [700, 600, 3600])

# ----------------------------------------------------------------- VI
h1('Kết quả')
h2('Tái hiện mô hình gốc')
table('Mô hình gốc trên tập bal (F1@mIoU ×100)',
      ['Tập', 'fast', 'hybrid', 'slow', 'Bài báo f/h/s', 'FB', 'Tốc độ'],
      [['SROIE', '38.1', '38.0', '66.2', '38.8/39.3/64.4', '6%', '3.6×'],
       ['HierText', '29.5', '29.7', '46.6', '28.8/29.1/43.2', '5%', '2.8×'],
       ['DocLayNet', '67.1', '77.5', '79.5', '67.2/77.7/80.4', '25%', '3.2×'],
       ['Dense200', '47.9', '62.2', '65.4', '46.8/61.3/61.5', '27%', '4.3×'],
       ['COCO', '77.7', '77.2', '77.4', '52.2/54.7/55.1', '18%', '2.2×']],
      [900, 520, 600, 520, 1300, 480, 580],
      foot='fast/hybrid: trung bình 3 seed; slow: greedy. FB: tỉ lệ khối hybrid giải mã lại. Tốc độ: fast so với slow, cùng lần chạy.')
para('Bảng IV xác nhận xu hướng của bài báo: bốn tập đầu khớp số của bài báo trong khoảng 1–4 điểm; trên SROIE và HierText, '
     'fast và hybrid gần bằng nhau và thua slow 28 và 17 điểm, còn trên DocLayNet và Dense200 hybrid gần slow. COCO cao hơn '
     'bài báo do tập con và prompt chỉ liệt kê category có trong ảnh, không ảnh hưởng so sánh ghép cặp. Hybrid chỉ giải mã '
     'lại 5–6% khối trên OCR so với 18–27% ở các tập khác: luồng MTP trên chữ sai *một cách tự tin*, nên (1) hiếm khi kích '
     'hoạt. Hình 4 thể hiện điều này: đường của hai tập OCR rơi thẳng xuống ngay ở hybrid. Fast sinh 4.6–5.9 token mỗi lượt '
     'forward và nhanh hơn slow 2.2–4.3 lần.')
figure(os.path.join(FIGDIR, 'fig10_tradeoff.png'),
       'Đánh đổi tốc độ và chất lượng của mô hình gốc: mỗi đường nối slow (tròn), hybrid (vuông) và fast (tam giác) của một tập.', 3.1)

h2('Phân tích lỗi (RQ1)')
table('Tách chênh lệch F1@0.5 slow−fast theo loại lỗi',
      ['Tập', 'Chênh', 'Nền', 'Bỏ sót', 'Lệch', 'Ghép lai'],
      [['SROIE', '17.9', '4.2', '9.4', '2.8', '0.7'], ['HierText', '17.7', '11.2', '4.9', '0.8', '0.2'],
       ['DocLayNet', '8.6', '−0.1', '7.8', '0.4', '0.3'], ['Dense200', '36.4', '8.7', '22.9', '1.4', '0.1'],
       ['COCO', '2.1', '3.1', '0.0', '−0.2', '0.0']],
      [1100, 760, 760, 760, 760, 760],
      foot='Điểm F1@0.5 fast lấy lại được nếu tỉ lệ lỗi loại đó bằng slow (không cộng dồn); tập dev, 3 seed.')
figure(os.path.join(FIGDIR, 'fig11_errors.png'),
       'Thành phần các box dự đoán theo loại lỗi (tập dev, 3 seed lấy mẫu). Box trên nền (cam) của fast lớn hơn hẳn slow '
       'trên HierText, Dense200 và SROIE; box ghép lai (vàng) nhỏ ở mọi tập.', 3.2)
para('Box ghép lai, giả thuyết ban đầu, chỉ chiếm 1.7–3.2% dự đoán và tối đa 0.7 điểm (Bảng V, Hình 5). Phần lớn khoảng '
     'cách đến từ box trên nền, trong đó nhiều box lặp lại cùng dòng chữ với tọa độ trôi dần (20.5% dự đoán fast trên '
     'HierText, 36% trên Dense200), và từ bỏ sót. Ở chế độ greedy, fast trên HierText sinh số box bằng 1.74 lần số nhãn, '
     '52% trong đó là box trên nền. Fast còn đọc sai chữ: F1@0.5 có xét chữ của fast/slow là 56.9/90.4 trên SROIE và '
     '36.5/63.6 trên HierText. Sai số tọa độ của các box đúng chủ yếu ≤ 2 bin ở cả ba chế độ.')
para('Ở mức tọa độ (Hình 6), MTP và NTP chính xác như nhau ở x1 (56.8% lệch ≤ 1 bin), nơi cả hai không có tiền tố; NTP chỉ '
     'hơn ở y1, x2, y2 (mIoU 68.9 so với 64.1). Sai số trung bình của MTP là 47.5 bin so với 20.2 của NTP: lỗi của MTP là '
     'bước nhảy xa sang tọa độ của đối tượng khác. Chấm lại bản nháp trong ±8 bin bằng NTP chỉ tăng tỉ lệ ≤ 1 bin từ 58.8 '
     'lên 60.4%, nên hướng kiểm tra cục bộ theo loại khối bị dừng; đồ án ưu tiên dạy MTP sinh đúng chuỗi (C2) và đưa sự phụ '
     'thuộc vào mạng chính (C3b).')
figure(os.path.join(FIGDIR, 'fig12_ntp_mtp.png'),
       'Tỉ lệ tọa độ lệch ≤ 1 bin trên 16 165 khối held-out (teacher-forced).', 3.2)

h2('Tự chưng cất C2 v1 và chẩn đoán quên')
table('C2 v1, seed 0: fast và slow (F1@mIoU ×100)',
      ['Tập', 'f gốc', 'f giả', 'f thật', 's gốc', 's giả', 's thật'],
      [['SROIE', '38.1', '41.6', '61.5', '66.2', '67.2', '70.6'],
       ['HierText', '29.5', '30.9', '18.0', '46.6', '48.2', '43.1'],
       ['DocLayNet', '67.1', '73.3', '70.3', '79.5', '80.6', '82.5'],
       ['Dense200', '47.9', '43.8', '16.5', '65.4', '69.4', '55.3'],
       ['COCO', '77.7', '70.8', '72.7', '77.4', '77.2', '78.0']],
      [1000, 650, 650, 650, 650, 650, 650],
      foot='f/s: fast (3 seed) và slow (greedy); giả/thật: huấn luyện bằng nhãn giả/nhãn thật trên cùng ảnh.')
para('Với nhãn giả, fast của v1 tăng trên SROIE (+3.5), HierText (+1.4) và DocLayNet (+6.3), chủ yếu nhờ biết dừng: số box '
     'thừa của fast greedy trên SROIE giảm từ 2761 xuống 212 và trên HierText từ 2231 xuống 337. Tuy nhiên fast giảm 6.9 '
     'điểm trên COCO và 4.1 điểm trên Dense200 (Bảng VI). Arm nhãn thật tăng mạnh trên SROIE (+23.4) vì nhãn SROIE có cùng '
     'quy ước dòng với tập eval, nhưng sụp trên HierText (−11.5) và Dense200 (−31.3): mô hình học kiểu gán nhãn của từng bộ '
     'thay vì cách giải mã tốt hơn, còn nhãn giả giữ đúng quy ước đầu ra của chính mô hình. Arm này cũng giảm 5.1 điểm trên '
     'COCO, nên sự quên đến từ hỗn hợp huấn luyện thiên về OCR chứ không riêng do nhãn giả.')
figure(os.path.join(HINH, 'fig4_loop.png'),
       'Cùng một ảnh COCO (prompt: orange), fast greedy: mô hình gốc trả 2 box rồi kết thúc; C2 v1 lặp box gần toàn ảnh đến '
       'giới hạn 8192 token.', 3.2)
para('Phân tích dự đoán của v1 cho thấy hai lỗi tách biệt. (1) Vòng lặp: 21/200 lượt fast trên COCO (15/50 ảnh) không bao '
     'giờ kết thúc; sau các box đúng, MTP lặp box gần toàn ảnh với y trôi dần tới giới hạn 8192 token, khoảng 1365 box mỗi '
     'lượt (Hình 7), trong khi mô hình gốc không có lượt nào như vậy. (2) Trôi phân phối: bỏ các ảnh lặp, fast vẫn giảm 4.7 '
     'điểm trên COCO. Nguyên nhân hợp lý nhất là 80% đích huấn luyện là câu trả lời OCR dài (trung vị 374–667 token, đến 184 '
     'box), khiến MTP học tiên nghiệm "sau một box luôn còn box nữa"; phần COCO dùng nhãn thật theo thứ tự của bộ dữ liệu '
     'nên neo luồng fast kém, và bộ chọn checkpoint chỉ thấy 10 ảnh COCO, không đo tỉ lệ lặp. Loss held-out tăng từ 2.86 lên '
     '3.72 sau 6 epoch trong khi loss train giảm. Đây là cơ sở của v2.')

h2('Tự chưng cất C2 v2 (RQ2)')
table('C2 so với mô hình gốc (seed huấn luyện 0, tập bal, F1@mIoU ×100)',
      ['Tập', 'f gốc', 'f v1', 'f v2', 'h gốc', 'h v2', 's gốc', 's v2', 'Δ gốc', 'Δ v2'],
      [['SROIE', '38.1', '41.6', '39.0', '38.0', '39.4', '66.2', '66.3', '28.1', '27.3'],
       ['HierText', '29.5', '30.9', '32.1', '29.7', '32.0', '46.6', '47.5', '17.1', '15.4'],
       ['DocLayNet', '67.1', '73.3', '71.6', '77.5', '80.2', '79.5', '79.9', '12.4', '8.3'],
       ['Dense200', '47.9', '43.8', '53.6', '62.2', '60.3', '65.4', '64.6', '17.5', '11.0'],
       ['COCO', '77.7', '70.8', '76.7', '77.2', '78.1', '77.4', '78.1', '−0.3', '1.4']],
      [960, 438, 438, 438, 438, 438, 438, 438, 438, 438],
      foot='f, h, s: fast, hybrid (trung bình 3 seed giải mã) và slow (greedy). Δ: khoảng cách slow − fast. COCO fast v2: 76.7 ± 1.0.')
para('So với gốc, v2 tăng fast trên HierText (+2.6), DocLayNet (+4.5), Dense200 (+5.7) và SROIE (+0.9; greedy 35.2 → 39.5); '
     'F1@0.95 của fast cũng tăng trên bốn tập này, tức các box đúng khít hơn. Hybrid tăng trên HierText (+2.3), DocLayNet '
     '(+2.7) và COCO (+0.9). Sự sụt giảm của v1 trên COCO biến mất: fast greedy 77.5 so với 77.3 của gốc (v1: 64.8), hybrid '
     'và slow cao hơn gốc. Khoảng cách slow−fast thu hẹp trên bốn tập (cột Δ của Bảng VII); khác v1, slow gần như giữ '
     'nguyên nên phần tăng của fast là phần thu hẹp thật. Số lượt sinh chạm giới hạn 8192 token trên 2250 lượt giảm từ 39 '
     '(gốc) xuống 25 (v1: 90). Đổi lại, v2 tăng SROIE ít hơn v1 (+0.9 so với +3.5) và hybrid trên Dense200 giảm 1.9 điểm '
     'khi lấy mẫu (greedy lại tăng 2.2), nhiều khả năng là nhiễu giữa các seed. Hình 8 tóm tắt F1@mIoU của fast; Hình 9 '
     'minh họa ảnh SROIE có mức tăng lớn nhất: fast gốc dừng sau 3 box, v2 đọc gần đủ hóa đơn như slow.')
figure(os.path.join(FIGDIR, 'fig8_c2v2.png'),
       'F1@mIoU chế độ fast của mô hình gốc, C2 v1 và C2 v2; vạch đen là slow gốc (greedy).', 3.2)
figure(os.path.join(FIGDIR, 'fig15_qual_small.png'),
       'Ảnh SROIE có mức tăng lớn nhất của C2 v2 (ảnh được chọn, không phải ảnh điển hình), giải mã greedy.', 3.3)
table('RefCOCOg (400 câu): Acc@0.5 / mIoU ×100',
      ['Mode', 'Gốc', 'C2 v2', 'Δ Acc'],
      [['fast', '89.25 / 76.4', '89.25 / 76.8', '0.00'],
       ['hybrid (3 seed)', '91.17 / 79.0', '90.42 / 78.5', '−0.75'],
       ['slow greedy', '90.50 / 78.7', '90.25 / 78.4', '−0.25']],
      [1300, 1200, 1200, 800],
      foot='Một câu tương ứng 0.25 điểm.')
table('Bộ chọn checkpoint chống quên qua ba seed huấn luyện',
      ['Seed', 'Epoch', 'fast (gốc)', 'hybrid (gốc)', 'Lặp', 'Kết luận'],
      [['0', 'chọn', '66.1 (65.9)', '69.4 (68.3)', '0', 'Đạt'],
       ['1', '1', '72.7 (72.3)', '73.3 (74.3)', '1', 'Loại'],
       ['', '2', '71.0 (72.3)', '73.4 (74.3)', '0', 'Loại'],
       ['2', '1', '72.4 (72.3)', '74.2 (74.3)', '1', 'Loại'],
       ['', '2', '71.2 (72.3)', '72.7 (74.3)', '1', 'Loại']],
      [550, 650, 1150, 1150, 500, 850],
      foot='F1@mIoU greedy trên ảnh COCO held-out; seed 0 được kiểm tra trên tập held-out lớn hơn nên mốc gốc khác.')
para('Trên RefCOCOg (Bảng VIII), fast, mục tiêu của C2, giữ nguyên Acc@0.5 = 89.25 và mIoU tăng nhẹ; hybrid và slow chênh '
     '1–3 câu trên 400. Điểm yếu của v2 là độ ổn định giữa các seed huấn luyện (Bảng IX): chỉ seed 0 qua được bộ chọn '
     'checkpoint, seed 1 và 2 trượt với biên độ cỡ một ảnh (fast thấp hơn gốc 1.1–1.3 điểm hoặc một ảnh bị lặp trên 30 '
     'ảnh). Quy tắc không đổi giữa các seed để tránh chọn kết quả theo ý muốn, nên kết quả v2 là của một seed huấn luyện.')

h2('Head C3 và C3b (RQ3)')
table('C3 trên 16 165 khối held-out: mIoU / hit@0.95 (×100)',
      ['Tập', 'MTP gốc', 'C3 v1', 'C3 v2'],
      [['SROIE', '75.4 / 9.3', '78.2 / 8.9', '78.1 / 9.5'], ['HierText', '61.8 / 6.8', '62.1 / 6.3', '61.8 / 6.5'],
       ['DocLayNet', '78.7 / 45.5', '78.3 / 45.4', '77.7 / 45.2'], ['COCO', '38.9 / 11.6', '37.9 / 11.5', '37.7 / 10.7'],
       ['Tất cả', '64.6 / 13.4', '65.2 / 13.0', '64.9 / 13.1']],
      [1000, 1300, 1300, 1300],
      foot='Head dùng tọa độ chính nó vừa đoán (free-running).')
para('Head C3 v1 chỉ tăng mIoU 0.6 điểm, v2 tăng 0.3; hit@0.95 giảm nhẹ và COCO giảm 1.2 điểm (Bảng X). Tách theo khoảng '
     'cách giữa bản nháp và đích (Hình 10), head giúp các khối lệch xa nhưng làm hỏng các khối gần đúng, chiếm 44% số khối. '
     'Một head nhỏ trên đặc trưng đóng băng không tái tạo được thông tin mà mạng chính có khi thấy tiền tố tọa độ, nên sự '
     'phụ thuộc phải nằm trong mạng chính.')
figure(os.path.join(FIGDIR, 'fig13_c3_class.png'),
       'mIoU của head C3 v2 so với MTP gốc theo khoảng cách giữa bản nháp và đích.', 3.1)
table('C3b seed 0: theo dõi held-out khi huấn luyện (40 ảnh, ×100)',
      ['Epoch', 'Loss', 'F1@mIoU', 'F1@0.95', 'SROIE', 'HierText'],
      [['1', '0.631', '61.49', '33.90', '47.8', '32.6'],
       ['2 (lưu)', '0.354', '61.70', '34.39', '48.0', '33.2'],
       ['3', '0.323', '61.86', '34.55', '48.7', '33.1']],
      [800, 700, 850, 850, 800, 900],
      foot='fast greedy qua bộ tinh chỉnh; chưa phải so sánh ghép cặp với mô hình gốc trên tập bal.')
para('C3b được huấn luyện 3 epoch trên pool của C2 v2 (3.9 giờ kể cả chờ VRAM, đỉnh 9.7 GB, không lỗi); smoke test xác nhận '
     'loss bước 0 bằng loss của mô hình gốc và adapter nạp lại chính xác. Lượt tinh chỉnh sửa đúng 59% tọa độ bị làm hỏng '
     'kiểu box lân cận, 54% kiểu lệch ngẫu nhiên, và giữ nguyên 97% bản nháp đúng, tức không làm hỏng khối gần đúng như C3. '
     'F1@mIoU held-out tăng đều (Bảng XI). Đánh giá ghép cặp trên tập bal chưa hoàn tất nên lợi ích của C3b chưa được khẳng '
     'định.')

# ----------------------------------------------------------------- VII
h1('Thảo luận và kết luận')
bullets([
 '**RQ1.** Giải mã song song thua ở bố cục thẳng hàng vì MTP sinh sai *tập* box (lặp, nền, bỏ sót) và đọc sai chữ; nó '
 'sai một cách tự tin nên hybrid không can thiệp. Box ghép lai và lệch vài bin không phải nguyên nhân chính.',
 '**RQ2.** Tự chưng cất không cần nhãn thu hẹp khoảng cách trên bốn tập mà không quên COCO và RefCOCOg, và tốt hơn nhãn '
 'của bộ dữ liệu cho mục tiêu này; nhưng mức tăng trên SROIE nhỏ và mới đạt ở một trong ba seed.',
 '**RQ3.** Sự phụ thuộc giữa các tọa độ không học được trong head trên đặc trưng đóng băng; C3b đặt nó vào mạng chính và '
 'huấn luyện ổn định, nhưng cần đánh giá ghép cặp để kết luận.',
])
para('**Hạn chế.** Mỗi kết quả huấn luyện có một seed được đánh giá đầy đủ trên 50 ảnh mỗi bộ; chênh lệch dưới khoảng 1.5 '
     'điểm chưa đủ tin cậy. GPU dùng chung khiến mỗi lần đánh giá đầy đủ (2250 lượt sinh) mất 7–26 giờ và số đo tốc độ chỉ '
     'so tương đối. Đồ án có một đóng góp huấn luyện cho kết quả dương (C2 v2), một kết quả âm có chẩn đoán (C3) và một '
     'đóng góp chưa đánh giá đủ (C3b); Box-GRPO chưa được bắt đầu.')
para('**Kết luận.** Đồ án tái hiện LocateAnything-3B trên phần cứng không được hỗ trợ chính thức, chỉ ra rằng khoảng cách '
     'fast-slow chủ yếu do box trên nền, box lặp và bỏ sót, và cho thấy tự chưng cất từ chính chế độ slow cải thiện fast '
     'trên văn bản, tài liệu và cảnh dày đặc mà không cần nhãn người. Hướng tiếp theo: đánh giá ghép cặp C3b và kết hợp với '
     'C2 v2; ổn định C2 v2 bằng KL tới mô hình gốc trên ảnh tự nhiên; Box-GRPO [@grpo] với phần thưởng IoU sau khi ghép '
     'Hungarian theo từng khối để phạt trực tiếp box trên nền và vòng lặp.')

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
d.core_properties.title = 'Tự chưng cất và tinh chỉnh khối box cho giải mã song song trong LocateAnything-3B'
d.save(OUT)
print('saved', OUT, 'eqs', len(EQS), 'refs', len(ORDER))
