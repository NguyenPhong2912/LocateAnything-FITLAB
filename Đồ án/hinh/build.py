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
    para(title, 'table head')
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
    if foot:
        para(foot, 'table footnote')
    else:
        d.add_paragraph()

# ================================================================= CONTENT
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
 'LocateAnything-3B là mô hình thị giác-ngôn ngữ sinh hộp giới hạn (box) theo khối song song: ở chế độ fast, '
 'mỗi box gồm 6 token được đoán trọn trong một lượt forward nhờ multi-token prediction (MTP), nhanh hơn chế độ '
 'tự hồi quy (slow) từ 2 đến 4 lần nhưng thua slow rất xa trên hóa đơn, văn bản trong ảnh và tài liệu. Đồ án tái '
 'hiện mô hình trên GPU Quadro RTX 6000 (kiến trúc Turing, 24 GB, dùng chung với người khác), xây dựng bộ đánh giá '
 'ghép cặp có kiểm soát seed trên tập con cân bằng của năm bộ dữ liệu, và trả lời câu hỏi vì sao giải mã song song '
 'thua nặng nhất ở bố cục thẳng hàng. Phân tích lỗi cho thấy phần lớn khoảng cách đến từ box thừa trên nền, box lặp '
 'và đối tượng bị bỏ sót, còn box ghép lai giữa hai đối tượng chỉ chiếm dưới 1 điểm F1. Từ đó đồ án đề xuất tự chưng '
 'cất: dùng chính câu trả lời slow của mô hình làm nhãn để huấn luyện LoRA cho luồng MTP, không cần nhãn người. Phiên '
 'bản v2, có thêm nhãn giả cho ảnh tự nhiên và bộ chọn checkpoint chống quên, tăng F1@mIoU của fast trên HierText, '
 'DocLayNet và Dense200 lần lượt 2.6, 4.5 và 5.7 điểm, thu hẹp khoảng cách fast-slow trên DocLayNet từ 12.4 xuống 8.3 '
 'điểm, giảm số lượt sinh bị lặp từ 39 xuống 25 và giữ nguyên kết quả trên RefCOCOg, nhưng mới đạt ở một seed huấn '
 'luyện. Đồ án cũng báo cáo một kết quả âm có chẩn đoán cho head tọa độ phụ thuộc trên đặc trưng đóng băng, và xây '
 'dựng phương pháp tinh chỉnh khối box có điều kiện theo bản nháp với LoRA có cổng, huấn luyện ổn định nhưng chưa '
 'được đánh giá ghép cặp đầy đủ.')
p = d.add_paragraph(style='Keywords')
p.add_run('Từ khóa—').italic = True
p.add_run('định vị thị giác, giải mã song song, multi-token prediction, tự chưng cất, LoRA, OCR, phân tích lỗi')

# ----------------------------------------------------------------- I
h1('Giới thiệu')
para('Các mô hình thị giác-ngôn ngữ (vision-language model, VLM) hiện nay giải bài toán phát hiện và định vị đối tượng '
     'bằng cách sinh tọa độ dưới dạng token: mỗi box được chuỗi hóa thành nhiều token rời rạc và được giải mã lần lượt '
     '[@pix2seq,@qwenvl,@rex]. Cách làm này thống nhất nhiều tác vụ (phát hiện, đọc chữ, định vị theo câu mô tả, '
     'trỏ điểm) vào một giao diện sinh văn bản, nhưng chậm khi ảnh có hàng trăm đối tượng, vì số lượt forward tỉ lệ với '
     'số token đầu ra. LocateAnything [@la] đề xuất *Parallel Box Decoding*: mỗi box là một khối 6 token '
     '(<box>, x1, y1, x2, y2, </box>) được đoán trọn trong một lượt forward nhờ multi-token prediction (MTP) '
     '[@medusa,@mtp]. Mô hình cung cấp ba chế độ: **fast** (MTP thuần), **slow** (tự hồi quy, next-token prediction, NTP) '
     'và **hybrid** (MTP, quay về NTP khi khối sai cú pháp hoặc tọa độ lưỡng lự).')
para('Bảng 12 của bài báo gốc cho thấy một khoảng cách rõ rệt giữa các chế độ. Trên ảnh tự nhiên (COCO) fast gần bằng '
     'slow (52.2 so với 55.1 F1@mIoU), nhưng trên văn bản và tài liệu xếp thẳng hàng fast thua slow rất xa: SROIE 38.8 '
     'so với 64.4, HierText 28.8 so với 43.2. Hybrid, vốn được thiết kế để vá lỗi của fast, hầu như không giúp được '
     'trên OCR (SROIE 39.3). Phần hạn chế của bài báo cũng nêu học tăng cường và cải tiến luồng song song là hướng mở.')
para('Đồ án đặt ra ba câu hỏi nghiên cứu:')
bullets([
 '**RQ1.** Vì sao giải mã song song thua tự hồi quy nặng nhất ở bố cục thẳng hàng? Lỗi nằm ở tọa độ lệch vài bin, ở box '
 'ghép lai giữa hai đối tượng kề nhau, hay ở chỗ mô hình sinh sai tập box?',
 '**RQ2.** Có thể thu hẹp khoảng cách đó bằng huấn luyện nhẹ (LoRA hoặc head mới) trên một GPU 24 GB, không có nhãn '
 'mới, mà không làm giảm điểm trên ảnh tự nhiên và tác vụ định vị theo câu mô tả hay không?',
 '**RQ3.** Sự phụ thuộc giữa bốn tọa độ trong một khối nên được mô hình hóa ở đâu: trong một head nhỏ trên đặc trưng '
 'đóng băng hay bên trong mạng chính?',
])
para('Các đóng góp của đồ án gồm:')
bullets([
 '**Tái hiện trên phần cứng không được hỗ trợ.** Chạy LocateAnything-3B trên GPU Turing (không có bfloat16 phần cứng, '
 'không chạy được FlashAttention-2 và MagiAttention) bằng fp16 và các bản vá attention, kèm bộ đánh giá ghép cặp có '
 'kiểm soát seed, tập con cân bằng 5 bộ dữ liệu và hạ tầng chạy job dài trên GPU dùng chung.',
 '**Phân tích lỗi định lượng (C5).** Phân loại từng box dự đoán thành đúng, trùng, ghép lai, lệch vị trí, nền và bỏ '
 'sót; tách khoảng cách fast-slow theo loại lỗi; đo độ chính xác tọa độ của hai luồng NTP và MTP với cùng tiền tố.',
 '**Tự chưng cất AR→song song (C2).** Huấn luyện LoRA cho luồng MTP trên chính câu trả lời slow của mô hình, không cần '
 'nhãn người, có arm đối chứng dùng nhãn thật trên cùng ảnh; chẩn đoán hiện tượng quên ở bản v1 và thiết kế bản v2 có '
 'cơ chế chọn checkpoint nhìn thấy sự quên.',
 '**Head tọa độ phụ thuộc (C3) và tinh chỉnh khối box (C3b).** Hai phiên bản head x1→y1→x2→y2 trên đặc trưng đóng '
 'băng cho kết quả âm có chẩn đoán; từ đó đề xuất C3b, một lượt forward bổ sung đọc lại ảnh với toàn bộ box nháp, '
 'dùng LoRA có cổng để mọi luồng khác giữ nguyên như mô hình gốc.',
 '**Mã nguồn tái lập được.** Khoảng 16 nghìn dòng thư viện, 8 nghìn dòng script và 650 kiểm thử tự động.',
])
para('Phần còn lại của báo cáo được tổ chức như sau. Mục II điểm qua các công trình liên quan. Mục III mô tả mô hình gốc. '
     'Mục IV trình bày môi trường và cách tái hiện trên Turing. Mục V mô tả dữ liệu và giao thức đánh giá. Mục VI trình bày '
     'các phương pháp đề xuất. Mục VII mô tả cấu trúc mã nguồn. Mục VIII báo cáo kết quả, Mục IX thảo luận và Mục X kết luận.')

wide_begin()
figure(os.path.join(HINH, 'fig1_model.png'),
       'Kiến trúc LocateAnything-3B và ba chế độ giải mã. Phần LoRA chỉ được gắn vào bộ giải mã ngôn ngữ khi huấn luyện; '
       'trọng số gốc giữ nguyên.', 6.6)
wide_end()

# ----------------------------------------------------------------- II
h1('Công trình liên quan')
h2('Định vị đối tượng bằng mô hình thị giác-ngôn ngữ')
para('Pix2seq [@pix2seq] lần đầu biểu diễn phát hiện đối tượng như một bài toán mô hình hóa ngôn ngữ, với tọa độ lượng tử '
     'hóa thành token. Qwen2.5-VL [@qwenvl] và Rex-Omni [@rex] mở rộng ý tưởng này sang nhiều tác vụ định vị, sinh tọa độ '
     'tuần tự. Rex-Omni còn công bố gói dữ liệu đánh giá Rex-Omni-EvalData mà đồ án sử dụng. LocateAnything [@la] xây trên '
     'bộ mã hóa ảnh MoonViT [@kimi] và mô hình ngôn ngữ Qwen2.5 [@qwen], nối bằng MLP projector, và huấn luyện đồng thời '
     'hai mục tiêu NTP và MTP bằng một mặt nạ attention kép.')
h2('Giải mã song song và multi-token prediction')
para('Medusa [@medusa] gắn thêm nhiều đầu dự đoán để đoán trước vài token, rồi kiểm tra bằng cây attention. Gloeckle và '
     'cộng sự [@mtp] huấn luyện MTP ngay từ đầu và chỉ ra MTP giúp cả chất lượng lẫn tốc độ. Speculative decoding [@spec] '
     'dùng một mô hình nháp nhỏ và kiểm tra bằng mô hình lớn để giữ nguyên phân phối đầu ra. Điểm chung của các cách đoán '
     'song song là các token trong một khối được đoán độc lập về mặt điều kiện, vì vậy dễ sinh tổ hợp không nhất quán khi '
     'phân phối có nhiều đỉnh. Hydra [@hydra] khắc phục bằng các đầu nháp phụ thuộc tuần tự; Mask-Predict [@maskpredict] '
     'đoán lại lặp đi lặp lại các token kém tự tin. Hai ý tưởng này lần lượt là điểm xuất phát của C3 và C3b.')
h2('Chưng cất và tự chưng cất')
para('Chưng cất tri thức [@kd] và chưng cất mức chuỗi [@seqkd] cho phép mô hình trò học từ đầu ra của mô hình thầy. '
     'Medusa-2 [@medusa] tái sinh dữ liệu huấn luyện bằng chính mô hình để huấn luyện các đầu nháp mà không cần dữ liệu có '
     'nhãn; CLLM [@cllm] huấn luyện mô hình trên quỹ đạo Jacobi do chính nó sinh ra để giải mã song song hội tụ nhanh hơn. '
     'Trong đồ án, thầy và trò là cùng một mạng, chỉ khác cách giải mã (slow là thầy, fast là trò).')
h2('Tinh chỉnh tham số hiệu quả và hiện tượng quên')
para('LoRA [@lora] chỉ học thêm một phần hạng thấp cho mỗi ma trận chiếu, cho phép tinh chỉnh mô hình 3B trong 24 GB. '
     'Tinh chỉnh trên một miền hẹp có nguy cơ quên kiến thức cũ [@ewc], vì vậy đồ án luôn đánh giá lại COCO và RefCOCOg sau '
     'mỗi lần huấn luyện.')
h2('Công trình gần nhất')
para('GroundAnything [@ground] chuyển một VLM định vị tự hồi quy sang giải mã khuếch tán theo khối 32 token, huấn luyện lại '
     'nhiều giai đoạn với nhãn thật rồi học tăng cường GRPO [@grpo]. Công trình này so trực tiếp với các chế độ fast và '
     'hybrid của LocateAnything và vẫn ghi nhận khoảng cách lớn trên OCR (SROIE 43.6 so với 71.2 của bản tự hồi quy). '
     'Khác với GroundAnything, đồ án giữ nguyên mô hình đã phát hành, chỉ thêm LoRA, dùng nhãn tự sinh trên ảnh không nhãn, '
     'và đặt khối tinh chỉnh trùng đúng một box.')

# ----------------------------------------------------------------- III
h1('Mô hình gốc')
h2('Kiến trúc và biểu diễn đầu ra')
para('Hình 1 tóm tắt kiến trúc. Ảnh ở độ phân giải gốc được mã hóa bởi MoonViT, sau đó MLP chiếu các token ảnh sang không '
     'gian nhúng của Qwen2.5. Prompt văn bản theo mẫu của model card, ví dụ "Locate all the instances of the following '
     'categories in the image: …". Đầu ra là chuỗi <ref>nhãn</ref> theo sau là các khối <box>…</box>; nhiều nhãn nối '
     'bằng </c>. Tọa độ được chuẩn hóa về đoạn [0, 1000], mỗi giá trị nguyên là một token riêng (gọi là một *bin*). '
     'Với một ảnh rộng 1000 pixel, một bin tương ứng khoảng 1 pixel.')
h2('Ba chế độ giải mã')
para('Chế độ slow sinh một token mỗi lượt forward như mọi mô hình ngôn ngữ tự hồi quy. Chế độ fast đưa vào cửa sổ '
     '[t, M, M, M, M, M], trong đó M là token mặt nạ, và đọc ra cả 6 token của khối kế tiếp trong một lượt; trong cửa sổ '
     'này attention là hai chiều, nhưng các token mặt nạ không mang thông tin nên bốn tọa độ được đoán độc lập với nhau. '
     'Chế độ hybrid sinh khối bằng MTP như fast, rồi kiểm tra cú pháp và độ tự tin của từng tọa độ. Theo [@la], khối k bị '
     'giải mã lại bằng NTP khi sai cú pháp hoặc khi điều kiện lưỡng lự (1) đúng:')
eq(r'f_{k} = \mathbf{1}\left\lbrack p_{k} < 0.7 \land \Delta_{k} > 80 \right\rbrack')
para('trong đó fₖ = 1 nghĩa là khối k được giải mã lại, pₖ là xác suất của token tọa độ đứng đầu và Δₖ là hiệu giữa giá '
     'trị lớn nhất và nhỏ nhất trong 5 tọa độ có xác suất cao nhất. Nói cách khác, hybrid chỉ can thiệp khi mô hình vừa '
     'không tự tin vừa phân vân giữa các vị trí cách nhau hơn 80 bin. Như Mục VIII sẽ cho thấy, điều kiện này hiếm khi kích '
     'hoạt trên OCR, vì ở đó luồng MTP sai một cách tự tin.')
h2('Huấn luyện gốc với mặt nạ kép')
para('Mô hình gốc được huấn luyện đồng thời hai mục tiêu trong một lượt forward. Chuỗi đầu vào gồm phần NTP (chuỗi đáp án '
     'thật, mặt nạ nhân quả) nối với phần MTP (các cửa sổ mặt nạ, mỗi cửa sổ chỉ nhìn thấy tiền tố trước khối của nó). '
     'Mã huấn luyện chính thức chạy trên MagiAttention [@magi] để hỗ trợ mặt nạ không đều này, vốn chỉ có cho GPU Hopper '
     'và Blackwell. Đồ án viết lại mặt nạ kép bằng scaled dot-product attention (SDPA) của PyTorch [@pytorch] (Mục VI-B).')

# ----------------------------------------------------------------- IV
h1('Môi trường và tái hiện trên GPU Turing')
h2('Phần cứng và phần mềm')
para('Máy thực nghiệm là một container trên máy chủ FITLAB-02 với một Quadro RTX 6000 24 GB (Turing, sm_75), driver '
     '595.91.07, 40 nhân CPU và 188 GB RAM. GPU dùng chung với container khác, thường chiếm 12–22 GB và 100% công suất. '
     'Phần mềm gồm Python 3.12, PyTorch 2.10 (CUDA 12.8), Transformers 4.57.1 [@hf] và PEFT 0.21 [@peft]. Trọng số [@card] '
     '(7.66 GB) và dữ liệu nằm trên ổ mạng NFS dùng chung; mạng của phòng máy chập chờn nên mọi lần tải đều dùng script có '
     'thử lại, tải tiếp và kiểm tra sha256.')
h2('Các thay đổi để chạy được trên Turing')
para('Mô hình gốc được huấn luyện bằng bf16, và mã của nó gọi trực tiếp FlashAttention-2 [@flash2] và MagiAttention. Các '
     'kernel này chỉ hỗ trợ kiến trúc Ampere (sm_80) trở lên; nhánh flash trong SDPA của PyTorch cũng báo lỗi trên máy này. '
     'Turing không có Tensor Core bf16, nên phép nhân ma trận bf16 chạy giả lập và rất chậm. FlashAttention bản đầu '
     '[@flash1] có chạy trên Turing nhưng có giao diện khác bản 2 nên không thay thế trực tiếp được. Đồ án vì vậy:')
bullets([
 'chạy mô hình ở fp16 [@amp] với nhánh memory-efficient của SDPA;',
 'vá attention của ViT: mặt nạ dày [1, N, N] của mã gốc buộc SDPA dùng nhánh toán học fp32 và tràn bộ nhớ với ảnh lớn, '
 'nên được thay bằng SDPA 4 chiều theo từng ảnh;',
 'cắt lm_head chỉ tính 6 hàng logit cuối khi giải mã, thay vì toàn bộ chuỗi;',
 'không sửa thư mục trọng số: mọi thay đổi là monkeypatch trong gói của đồ án và được ghi lại trong nhật ký thí nghiệm.',
])
para('Để kiểm chứng fp16, đồ án chạy cùng 5 ảnh ở cả fp16 và fp32 và ghép các box của hai lần chạy: 99.7% cặp box có '
     'IoU ≥ 0.95, không có NaN. Đỉnh VRAM khi suy luận là 7.0–7.8 GB, nên còn chỗ cho người dùng khác.')
h2('Vận hành trên GPU dùng chung')
para('GPU dùng chung đặt ra nhiều vấn đề vận hành mà đồ án phải giải quyết bằng mã:')
bullets([
 '**Chờ và giữ VRAM.** Các job nạp trọng số sẵn vào RAM, chờ đến khi đủ bộ nhớ trống rồi mới chuyển lên GPU, sau đó giữ '
 'trước lượng VRAM cần thiết trong bộ cấp phát của PyTorch để không bị job khác chiếm mất giữa chừng.',
 '**Đẩy lớp xuống CPU.** Khi GPU bận, một phần lớp giải mã được đẩy xuống RAM và nạp lại theo luồng; kết quả số học giống '
 'hệt, chỉ chậm hơn. Một tiến trình phụ tận dụng VRAM còn thừa để chạy đánh giá ở chế độ này và nhường GPU khi job huấn '
 'luyện chính có chỗ.',
 '**Chịu được sự cố.** Container bị khởi động lại ba lần và ổ NFS mất kết nối một lần trong lúc huấn luyện. Mọi job ghi '
 'kết quả nối tiếp, checkpoint đặt trên ổ mạng, và một chuỗi job có watchdog tự chạy lại từ chỗ dừng; chuỗi chỉ thử lại '
 'khi lỗi do thiếu VRAM, lỗi khác thì dừng ngay.',
 '**Số đo tốc độ.** Vì GPU bị chia sẻ, tốc độ chỉ được so tương đối với chế độ slow trong cùng một lần chạy.',
])

# ----------------------------------------------------------------- V
h1('Dữ liệu và giao thức đánh giá')
h2('Dữ liệu đánh giá')
para('Dữ liệu đánh giá lấy từ gói Rex-Omni-EvalData [@rex], gồm SROIE [@sroie] (hóa đơn quét, mỗi box là một dòng chữ), '
     'HierText [@hiertext] (văn bản trong ảnh tự nhiên, mức từ), DocLayNet [@doclaynet] (bố cục trang tài liệu, 11 loại '
     'vùng), Dense200 (cảnh có rất nhiều đối tượng) và COCO val2017 [@coco]. Bảng I tóm tắt các tập.')
table('Các tập dữ liệu đánh giá (tập con bal)',
      ['Tập', 'Loại', 'Ảnh', 'Box/ảnh'],
      [['SROIE', 'Hóa đơn, dòng chữ', '50', '≈ 53'],
       ['HierText', 'Chữ trong cảnh', '50', '≈ 44'],
       ['DocLayNet', 'Bố cục tài liệu', '50', '≈ 16'],
       ['Dense200', 'Cảnh dày đặc', '50', '≈ 92'],
       ['COCO', 'Ảnh tự nhiên', '50', '≈ 7'],
       ['RefCOCOg', 'Định vị theo câu', '400 câu', '1']],
      [1100, 1700, 900, 1100],
      foot='Số box/ảnh là trung bình của tập dev tương ứng, tập bal được lấy mẫu phân tầng theo số box nên có phân phối tương tự.')
h2('Tập con cân bằng bal')
para('Chạy toàn bộ các tập trên một GPU dùng chung không khả thi: một lần đánh giá đầy đủ trên tập con đã mất 7–26 giờ. '
     'Đồ án dùng tập con **bal**: 50 ảnh mỗi bộ, lấy mẫu phân tầng theo số box nhãn và xếp hạng bằng hàm băm cố định. '
     'Tập này ra đời từ một bài học: phiên bản đầu cắt 50 ảnh đầu tiên của tập dev, mà tập dev lại được sắp theo tầng số '
     'box, nên COCO chỉ còn các ảnh có 1–2 đối tượng (trung bình 1.5 so với 7.8 box/ảnh của dev) và F1@mIoU của COCO lên '
     'tới 88, cao hơn bài báo 35 điểm. Sau khi phát hiện, toàn bộ mốc so sánh được chạy lại trên bal.')
h2('Dữ liệu huấn luyện và tách sạch')
para('Ảnh huấn luyện lấy từ tập train chính thức của SROIE, HierText, DocLayNet (8 trong 29 shard) và COCO train2017, '
     'khoảng 31 GB. Mọi ảnh trùng với tập đánh giá bị loại theo tên tệp và theo băm nội dung (ảnh SROIE có nhiều bản '
     'sao khác tên). Với RefCOCOg [@refcocog,@umd] (tập val theo phân chia umd), các ảnh xuất hiện trong pool huấn luyện '
     'cũng bị loại. Mỗi lần huấn luyện tách 15% ảnh làm tập held-out cho chọn checkpoint.')
h2('Độ đo')
para('Độ đo chính là F1 theo cách tính của bộ đánh giá LocateAnything, đã được đối chiếu với mã của Rex-Omni bằng kiểm thử. '
     'Một box dự đoán b khớp nhãn g khi độ chồng lấp (2) vượt ngưỡng t; mỗi nhãn chỉ được khớp một lần.')
eq(r'IoU(b,g) = \frac{|b \cap g|}{|b \cup g|}')
para('Sau khi ghép, TP là số box khớp đúng, FP là số box thừa và FN là số nhãn bị bỏ sót. Độ chính xác P, độ phủ R và F1 '
     'tính theo (3):')
eq(r'P = \frac{TP}{TP + FP},\quad R = \frac{TP}{TP + FN},\quad F_{1} = \frac{2PR}{P + R}')
para('F1@0.5 dễ đạt, F1@0.95 đòi hỏi box gần như trùng khít. Chỉ số chính F1@mIoU là trung bình trên 10 ngưỡng (4), tính '
     'theo từng ảnh rồi lấy trung bình:')
eq(r'F_{1}@mIoU = \frac{1}{10}\sum_{t \in \{ 0.50,0.55,\ldots,0.95\}}F_{1}@t')
para('Với RefCOCOg, mỗi câu mô tả có đúng một đối tượng, nên độ đo là Acc@0.5: tỉ lệ câu có box đầu tiên đạt IoU ≥ 0.5.')
h2('Giao thức so sánh')
para('Mỗi cấu hình chạy 3 seed lấy mẫu (nhiệt độ 0.7, top-p 0.9, repetition penalty 1.1, tối đa 8192 token mới), theo '
     'đúng thiết lập của bài báo, cộng một lần greedy làm mốc tất định. Mọi so sánh đều **ghép cặp**: cùng ảnh, cùng seed '
     '(cùng dãy số ngẫu nhiên), cùng máy, chỉ khác trọng số hoặc cách giải mã. Mỗi lượt sinh được lưu kèm commit, máy, '
     'dtype, chế độ, seed, độ phân giải, thời gian và đỉnh VRAM. Bài báo gốc đo trên H100, bf16 và toàn bộ tập, nên số của '
     'bài báo chỉ dùng để so xu hướng. Yêu cầu bắt buộc: không được giảm điểm trên COCO và RefCOCOg.')

# ----------------------------------------------------------------- VI
h1('Phương pháp')
h2('Phân tích lỗi luồng song song (C5)')
para('Mỗi box dự đoán được gán đúng một loại theo thứ tự ưu tiên: **đúng** (IoU ≥ 0.5 với một nhãn chưa ghép), **trùng** '
     '(khớp một nhãn đã được ghép), **ghép lai** hay *Frankenbox* (cặp x khớp một đối tượng, cặp y khớp một đối tượng '
     'khác), **lệch vị trí** (chạm nhãn nhưng IoU < 0.5) và **nền** (không chạm nhãn nào). Nhãn không có box khớp là '
     '**bỏ sót**. Box gần trùng (IoU > 0.8 với một box khác cùng lượt) được đếm riêng. Với OCR, đồ án tính thêm F1@0.5 '
     'có xét chữ: một box chỉ được tính đúng khi chuỗi ký tự cũng khớp.')
para('Để biết loại lỗi nào gây ra bao nhiêu phần khoảng cách, đồ án thay tỉ lệ lỗi (trên mỗi nhãn) của fast cho một loại '
     'bằng tỉ lệ của slow, giữ nguyên các loại khác, rồi tính lại F1@0.5. Phần F1 lấy lại được là đóng góp của loại lỗi đó; '
     'các phần này không cộng dồn được vì các loại lỗi tương tác với nhau.')
para('Ngoài ra, đồ án đo trực tiếp độ chính xác tọa độ của hai luồng trong điều kiện teacher-forcing: với mỗi khối box '
     'của tập held-out, cùng một lượt forward cho ra phân phối tọa độ của luồng MTP (không thấy tọa độ nào của box) và '
     'của luồng NTP (tọa độ thứ j thấy j−1 tọa độ thật trước nó). Cột x1 là phép so sánh công bằng vì cả hai luồng đều '
     'không có tiền tố; các cột sau cho biết NTP hưởng lợi bao nhiêu từ tiền tố tọa độ.')

h2('Tự chưng cất AR→song song (C2 v1)')
para('Ý tưởng của C2: chế độ slow của chính mô hình đã tốt hơn fast nhiều trên OCR, nên có thể dùng câu trả lời slow làm '
     'nhãn để dạy luồng MTP. Cách này không cần nhãn người, giữ đúng quy ước đầu ra của mô hình (thứ tự box, cách tách dòng, '
     'cách viết nhãn) và có thể áp dụng cho ảnh không nhãn. Quy trình ở Hình 2 gồm bốn bước:')
bullets([
 '**Sinh nhãn giả.** Giải mã slow greedy trên ảnh train chính thức của SROIE, HierText và DocLayNet đã lọc trùng. Thu '
 'được 795/800 câu trả lời hợp lệ sau 7.9 giờ GPU. So với nhãn thật, nhãn giả đạt F1@mIoU 69.7 (SROIE), 50.6 (HierText) '
 'và 80.3 (DocLayNet), cao hơn fast gốc 13–31 điểm, tức là thầy thật sự giỏi hơn trò.',
 '**Dựng chuỗi huấn luyện.** Mỗi mẫu được dựng thành phần NTP và phần MTP theo khối; mặt nạ attention kép được viết lại '
 'bằng SDPA và kiểm thử tương đương với mặt nạ của mã gốc trên mô hình nhỏ khởi tạo ngẫu nhiên.',
 '**Huấn luyện LoRA.** Hàm mất mát (5) cộng hai luồng; LoRA được gắn vào toàn bộ phép chiếu của bộ giải mã.',
 '**Chọn checkpoint.** Đánh giá sinh trên 40 ảnh held-out sau mỗi epoch, dừng sớm theo F1@mIoU.',
])
eq(r'\mathcal{L} = \mathcal{L}_{ntp} + w\,\mathcal{L}_{mtp},\quad w = 1')
para('Gọi ŷ là câu trả lời của thầy, I là ảnh, q là prompt. Luồng NTP học đoán token kế tiếp như thông thường (6); luồng '
     'MTP học đoán cùng lúc cả 6 token của khối thứ k chỉ từ các khối trước nó (7), đúng như lúc giải mã fast:')
eq(r'\mathcal{L}_{ntp} = - \frac{1}{T}\sum_{t = 1}^{T}\log p_{\theta}\left( \hat{y}_{t} \mid \hat{y}_{< t},I,q \right)')
eq(r'\mathcal{L}_{mtp} = - \frac{1}{6K}\sum_{k = 1}^{K}\sum_{j = 1}^{6}\log p_{\theta}\left( \hat{y}_{k,j} \mid \hat{y}_{< k},I,q \right)')
para('Trọng số gốc W₀ đóng băng; mỗi ma trận chiếu chỉ học thêm phần hạng thấp BA theo (8), nên số tham số huấn luyện chưa '
     'đến 1% mô hình và vừa GPU 24 GB:')
eq(r'W = W_{0} + \frac{\alpha}{r}BA,\quad B \in \mathbb{R}^{d \times r},\ A \in \mathbb{R}^{r \times k},\ r = 16')
para('Pool huấn luyện gồm 1000 ảnh: khoảng 267 ảnh cho mỗi bộ OCR/tài liệu và 200 ảnh COCO dùng nhãn thật để chống quên '
     '(replay). Arm đối chứng **nhãn thật** dùng nhãn của bộ dữ liệu trên đúng các ảnh đó, cùng lịch huấn luyện và seed. '
     'Hiệu ứng của tự chưng cất vì vậy là hiệu giữa hai arm, chứ không chỉ là hiệu so với mô hình gốc. Bảng II tóm tắt cấu '
     'hình và chi phí.')
table('Cấu hình huấn luyện và chi phí của C2',
      ['Mục', 'Giá trị'],
      [['Pool v1', '1000 ảnh: SROIE 266, HierText 267, DocLayNet 267, COCO 200 (nhãn thật)'],
       ['Pool v2', '1000 ảnh: SROIE 217, HierText 217, DocLayNet 218, COCO 348 (nhãn giả)'],
       ['Held-out', '100 mẫu tính loss, 40 ảnh (10/bộ) đánh giá sinh'],
       ['LoRA', 'r 16, α 32, dropout 0.05; q, k, v, o, gate, up, down'],
       ['Tối ưu', 'AdamW [@adamw], lr 1e-4 cosine [@sgdr], warmup 5%, tích lũy 16, clip 1.0'],
       ['Chuỗi', '≤ 8192 token, ≤ 64 khối MTP/mẫu, fp16 AMP, gradient checkpointing [@ckpt]'],
       ['Lịch', 'v1: tối đa 8 epoch, dừng sớm (kiên nhẫn 2); v2: 2 epoch'],
       ['VRAM / thời gian', 'Đỉnh 11.1 GB; 1.1–2.3 giờ/epoch trên GPU dùng chung'],
       ['Nhãn giả', 'v1: 800 ảnh, 795 hợp lệ, 7.9 giờ; v2: thêm 348 ảnh COCO']],
      [1250, 3650])

figure(os.path.join(HINH, 'fig2_c2.png'),
       'Quy trình tự chưng cất C2: thầy là chính mô hình ở chế độ slow, trò là luồng MTP được thêm LoRA; đánh giá ghép cặp '
       'với mô hình gốc và arm nhãn thật.', 3.3)

h2('Phiên bản v2: chống quên kiến thức')
para('Chẩn đoán ở Mục VIII-E cho thấy bản v1 gây vòng lặp vô hạn và làm giảm điểm trên COCO. Bản v2 thay đổi ba điểm:')
bullets([
 '**D1 – Nhãn giả cho cả COCO.** COCO cũng dùng câu trả lời slow greedy của mô hình thay cho nhãn thật, và tăng lên khoảng '
 '35% pool (trọng số lấy mẫu 1.6). Luồng MTP nhờ vậy học nhiều câu trả lời ngắn có kết thúc, theo đúng thứ tự box của '
 'chính mô hình.',
 '**D2 – Lịch ngắn.** Chỉ huấn luyện 2 epoch, vì mọi lần chạy v1 đều đạt tốt nhất ở các epoch đầu và loss held-out tăng '
 'đều sau đó.',
 '**D3 – Chọn checkpoint nhìn thấy sự quên.** Sau huấn luyện, mỗi epoch được giải mã fast và hybrid greedy trên ảnh COCO '
 'held-out cạnh mô hình gốc. Một epoch bị loại nếu có lượt lặp nhiều hơn mô hình gốc hoặc F1 COCO thấp hơn gốc quá 1 '
 'điểm; nếu không epoch nào đạt, seed đó không được đánh giá. Quy tắc giữ nguyên cho mọi seed.',
])
para('Một phương án dự phòng (D4: thêm KL tới mô hình gốc trên ảnh tự nhiên) đã được thiết kế nhưng chưa dùng, vì D1–D3 '
     'đã đủ cho seed 0.')

h2('Head tọa độ phụ thuộc (C3)')
para('Phân tích lỗi gợi ý rằng bốn tọa độ trong một khối MTP được đoán độc lập, nên C3 thử thêm một head nhỏ đoán tuần '
     'tự x1→y1→x2→y2, mỗi tọa độ thấy các tọa độ đã đoán trước nó, kèm hồi quy phần lệch dưới mức bin. Head chỉ được '
     'huấn luyện trên trạng thái ẩn đã trích sẵn của mô hình đóng băng (124 040 khối box từ 5022 ảnh), nên rẻ và không '
     'thể làm hỏng mô hình. Bản v1 dùng trạng thái ẩn gộp của khối; bản v2 thêm cross-attention tới trạng thái ẩn của '
     'các token ảnh, scheduled sampling và một số hạng KL. Cả hai được đánh giá teacher-forced trên 16 165 khối box '
     'held-out, theo hai cách: TF (head thấy tọa độ thật trước nó) và free (head dùng tọa độ chính nó vừa đoán).')

h2('Tinh chỉnh khối box có điều kiện theo bản nháp (C3b)')
para('Kết quả âm của C3 (Mục VIII-G) cho thấy sự phụ thuộc giữa các tọa độ phải được tính bên trong mạng chính, nơi các '
     'tọa độ vừa nhìn thấy nhau vừa đọc lại được ảnh. C3b hiện thực ý này theo kiểu Mask-Predict [@maskpredict] với đơn '
     'vị là một box. Sau khi fast sinh bản nháp (x1′, y1′, x2′, y2′) cho một khối, C3b chạy thêm một lượt forward với cửa '
     'sổ (9) ở đúng các vị trí của khối, với đích là 6 token đúng [<box>, x1, y1, x2, y2, </box>]:')
eq(r'\tilde{w}_{k} = [\,t_{n-1},\ \langle box\rangle,\ x_1^{\prime},\ y_1^{\prime},\ x_2^{\prime},\ y_2^{\prime}\,]')
para('Attention trong cửa sổ là hai chiều, nên mỗi hàng tọa độ thấy cả bốn tọa độ nháp và đi qua toàn bộ 36 lớp của mạng '
     'để đọc lại ảnh. Cửa sổ dùng lại KV cache của tiền tố và không ghi thêm vào cache. Vì mặt nạ suy luận của mã gốc chỉ '
     'chuyển sang hai chiều khi token cuối là token mặt nạ, C3b truyền một mặt nạ 4 chiều tường minh thay vì sửa mã gốc; '
     'kiểm thử xác nhận lượt forward lúc giải mã khớp với lượt forward lúc huấn luyện (sai số dưới 1e-4).')
para('Điểm khác biệt chính là **LoRA có cổng**: nhánh LoRA chỉ bật trong lượt tinh chỉnh, theo (10), trong đó g = 1 ở lượt '
     'tinh chỉnh và g = 0 ở mọi lượt khác:')
eq(r'W(g) = W_{0} + g\,\frac{\alpha}{r}BA,\quad g \in \{0,1\}')
para('Nhờ vậy bản nháp, luồng tự hồi quy, các khối chữ và KV cache giống hệt mô hình gốc từng bit: chế độ slow và phần '
     'tự hồi quy của hybrid không thể bị giảm điểm. Bản nháp dùng để huấn luyện được tạo theo bốn cách (Bảng III), trong '
     'đó cách chính là bản nháp thật của mô hình gốc (on-policy). Hàm mất mát là entropy chéo trung bình trên 6 hàng của '
     'cửa sổ, với đích là nhãn giả của pool C2 v2. Hình 3 minh họa hai lượt forward.')
wide_begin()
figure(os.path.join(HERE, 'fig', 'fig14_c3b.png'),
       'Cơ chế C3b. Lượt ① là lượt nháp MTP của mô hình gốc; lượt ② đưa bản nháp vào lại đúng các vị trí của khối với '
       'attention hai chiều, nên mỗi tọa độ thấy cả box nháp và đọc lại ảnh trước khi được đoán lại. LoRA chỉ bật ở lượt ②.', 6.6)
wide_end()
table('Cách tạo bản nháp khi huấn luyện C3b',
      ['Kiểu', 'Tỉ lệ', 'Bản nháp đầu vào'],
      [['self', '0.40', 'Bản nháp MTP thật của mô hình gốc'],
       ['jump', '0.25', '1–2 tọa độ chép từ một trong 8 box gần nhất (mô phỏng box ghép lai)'],
       ['clean', '0.20', 'Tọa độ đúng (học giữ nguyên bản nháp tốt)'],
       ['jitter', '0.15', 'Lệch ngẫu nhiên 1–8 bin ở một số tọa độ']],
      [700, 600, 3600])

# ----------------------------------------------------------------- VII
h1('Cấu trúc mã nguồn')
para('Mã nguồn tổ chức như Hình 4: mỗi thí nghiệm là một tệp YAML trong configs/, các điểm vào trong scripts/, thư viện '
     'lõi trong gói src/la, và đầu ra thô ghi vào runs/<máy>/<thời điểm>_<job>/ gồm cấu hình đã phân giải, preds.jsonl '
     '(mỗi dòng một lượt sinh), metrics.json và log. Bảng IV liệt kê vai trò các gói.')
figure(os.path.join(HINH, 'fig3_code.png'),
       'Cấu trúc mã nguồn và luồng dữ liệu giữa cấu hình, script, thư viện và thư mục run.', 3.3)
table('Các gói chính trong src/la',
      ['Gói / tệp', 'Vai trò'],
      [['data/', 'Đọc Rex-Omni, RefCOCOg và bộ train chính thức; tách train/held-out; lọc trùng tập eval; tập con bal'],
       ['model.py, turing.py, offload.py', 'Nạp fp16, vá SDPA của ViT, cắt lm_head, đẩy lớp xuống CPU, chờ và giữ VRAM'],
       ['decoding/', 'Vòng giải mã có đo đạc (tỉ lệ fallback theo loại khối, token/forward); biến thể penalty, verify, refine (C3b)'],
       ['runner/', 'Chạy eval có resume, seed tất định, ước tính thời gian, ghi provenance'],
       ['metrics/', 'F1 kiểu LocateAnything/COCO, Acc@0.5 cho RefCOCOg, phân loại lỗi C5; có kiểm thử đối chiếu'],
       ['train/', 'Chuỗi NTP+MTP, mặt nạ kép SDPA, LoRA và LoRA có cổng, vòng huấn luyện có checkpoint, C2, C3b'],
       ['heads/', 'Trích trạng thái ẩn và head tọa độ phụ thuộc C3 v1, v2']],
      [1500, 3400])
para('Các nguyên tắc tái lập được áp dụng xuyên suốt: (i) mọi job có thể chạy lại và tiếp tục từ chỗ dừng; (ii) chuỗi job '
     'tự động chỉ thử lại khi thiếu VRAM; (iii) mỗi bước được chạy thử đầu-cuối trên ít dữ liệu trước khi chạy lớn (smoke '
     'đo đỉnh VRAM, kiểm tra loss bước 0 bằng mô hình gốc, kiểm tra nạp lại adapter); (iv) khoảng 650 kiểm thử pytest cho '
     'metric, parser, mặt nạ, dữ liệu, vòng huấn luyện và bộ giải mã, chạy được trên CPU; (v) mọi quyết định và sự cố được '
     'ghi vào nhật ký thí nghiệm. Tổng cộng khoảng 16 nghìn dòng thư viện, 8 nghìn dòng script và 12.7 nghìn dòng kiểm thử.')

# ----------------------------------------------------------------- VIII
h1('Kết quả thực nghiệm')
h2('Tái hiện mô hình gốc')
table('Mô hình gốc trên tập bal (F1@mIoU ×100) so với bài báo',
      ['Tập', 'fast', 'hybrid', 'slow', 'Bài báo f/h/s'],
      [['SROIE', '38.1', '38.0', '66.2', '38.8/39.3/64.4'],
       ['HierText', '29.5', '29.7', '46.6', '28.8/29.1/43.2'],
       ['DocLayNet', '67.1', '77.5', '79.5', '67.2/77.7/80.4'],
       ['Dense200', '47.9', '62.2', '65.4', '46.8/61.3/61.5'],
       ['COCO', '77.7', '77.2', '77.4', '52.2/54.7/55.1']],
      [1080, 720, 792, 720, 1584],
      foot='fast/hybrid: trung bình 3 seed; slow: greedy. Bài báo đo trên H100, bf16, toàn bộ tập: chỉ so xu hướng.')
para('Bảng V xác nhận xu hướng của bài báo. Trên SROIE và HierText, fast và hybrid gần như bằng nhau và thua slow khoảng '
     '28 và 17 điểm; trên DocLayNet và Dense200 hybrid gần slow; trên COCO ba chế độ tương đương. Bốn tập đầu khớp số của '
     'bài báo trong khoảng 1–4 điểm. COCO cao hơn bài báo vì tập con 50 ảnh và cách lấy nhãn category theo gói eval (prompt '
     'chỉ liệt kê các category có trong ảnh); điều này không ảnh hưởng so sánh ghép cặp.')
table('Tốc độ và tỉ lệ fallback của mô hình gốc (tập bal, 3 seed)',
      ['Tập', 'Tăng tốc fast', 'Tăng tốc hybrid', 'Token/lượt fast', 'Fallback hybrid'],
      [['SROIE', '3.6×', '2.5×', '4.8', '6.3%'],
       ['HierText', '2.8×', '2.6×', '4.6', '5.3%'],
       ['DocLayNet', '3.2×', '2.2×', '5.2', '24.8%'],
       ['Dense200', '4.3×', '2.7×', '5.9', '27.2%'],
       ['COCO', '2.2×', '1.7×', '4.7', '18.4%']],
      [1000, 950, 1000, 1000, 950],
      foot='Tăng tốc so với slow trong cùng lần chạy, trên GPU dùng chung. Fallback: tỉ lệ khối bị hybrid giải mã lại bằng NTP.')
para('Bảng VI giải thích vì sao hybrid không cứu được OCR. Trên SROIE và HierText chỉ khoảng 5–6% khối bị giải mã lại, so '
     'với 18–27% trên các tập còn lại: luồng MTP trên chữ sai *một cách tự tin*, nên điều kiện (1) gần như không kích hoạt. '
     'Fast sinh trung bình 4.6–5.9 token mỗi lượt forward và nhanh hơn slow 2.2–4.3 lần; hybrid nhanh hơn 1.7–2.7 lần. Hình 5 vẽ lại các số này dưới dạng đánh đổi tốc độ–chất lượng: đường của hai tập OCR rơi thẳng xuống ngay ở hybrid.')
figure(os.path.join(HERE, 'fig', 'fig10_tradeoff.png'),
       'Đánh đổi tốc độ và chất lượng của mô hình gốc trên tập bal. Mỗi đường nối slow (tròn), hybrid (vuông) và fast '
       '(tam giác) của một tập. Trên SROIE và HierText, hybrid tụt gần hết xuống mức fast; trên DocLayNet và Dense200 '
       'hybrid giữ được gần mức slow.', 3.3)

h2('Phân tích lỗi (RQ1)')
table('Tách chênh lệch F1@0.5 slow−fast theo loại lỗi',
      ['Tập', 'Chênh', 'Nền', 'Bỏ sót', 'Lệch', 'Ghép lai'],
      [['SROIE', '17.9', '4.2', '9.4', '2.8', '0.7'],
       ['HierText', '17.7', '11.2', '4.9', '0.8', '0.2'],
       ['DocLayNet', '8.6', '−0.1', '7.8', '0.4', '0.3'],
       ['Dense200', '36.4', '8.7', '22.9', '1.4', '0.1'],
       ['COCO', '2.1', '3.1', '0.0', '−0.2', '0.0']],
      [1100, 760, 760, 760, 760, 760],
      foot='Số điểm F1@0.5 fast lấy lại được nếu tỉ lệ lỗi loại đó bằng slow (không cộng dồn); tập dev, 3 seed.')
para('Bảng VII cho thấy box ghép lai, vốn là giả thuyết ban đầu về điểm yếu của giải mã song song, rất hiếm: 1.7–3.2% số '
     'dự đoán và tối đa 0.7 điểm F1. Phần lớn chênh lệch đến từ box trên nền và đối tượng bị bỏ sót. Box trên nền bao gồm '
     'nhiều box gần trùng lặp (20.5% dự đoán fast trên HierText, 36% trên Dense200): luồng fast lặp lại cùng một dòng chữ '
     'với tọa độ trôi dần. Ở chế độ greedy, fast trên HierText sinh số box bằng 1.74 lần số nhãn, trong đó 52% là box trên '
     'nền. Trên OCR, fast còn đọc sai chữ: F1@0.5 có xét chữ của fast/slow là 56.9/90.4 trên SROIE và 36.5/63.6 trên '
     'HierText. Sai số tọa độ của các box đúng chủ yếu ≤ 2 bin ở cả ba chế độ, nên lỗi tọa độ nhỏ không phải nguyên nhân. Hình 6 cho thấy thành phần các box dự đoán của fast và slow trên từng tập.')
figure(os.path.join(HERE, 'fig', 'fig11_errors.png'),
       'Thành phần các box dự đoán theo loại lỗi C5 (tập dev, gộp 3 seed lấy mẫu). Phần màu cam (box trên nền) của '
       'fast lớn hơn hẳn slow trên HierText, Dense200 và SROIE; phần ghép lai (vàng) nhỏ ở mọi tập.', 3.3)
table('Độ chính xác tọa độ teacher-forced, 16 165 khối held-out (×100)',
      ['Tập', 'Luồng', 'Đúng bin', '≤ 1 bin', 'x1 ≤ 1', 'mIoU'],
      [['SROIE', 'MTP', '28.7', '62.9', '40.7', '74.4'], ['', 'NTP', '30.4', '66.0', '40.2', '75.9'],
       ['HierText', 'MTP', '28.6', '59.4', '60.2', '61.9'], ['', 'NTP', '33.8', '70.0', '60.1', '66.0'],
       ['DocLayNet', 'MTP', '52.7', '77.7', '87.2', '76.3'], ['', 'NTP', '57.5', '85.1', '87.3', '82.9'],
       ['COCO', 'MTP', '7.1', '17.6', '17.5', '38.3'], ['', 'NTP', '11.8', '30.2', '18.5', '49.5'],
       ['Tất cả', 'MTP', '30.4', '58.8', '56.8', '64.1'], ['', 'NTP', '34.9', '67.7', '56.8', '68.9']],
      [1000, 650, 800, 800, 800, 800],
      foot='NTP: tọa độ thứ j thấy j−1 tọa độ thật trước nó; x1 không có tiền tố nên là phép so sánh công bằng.')
para('Bảng VIII trả lời phần còn lại của RQ1. Ở tọa độ x1, khi cả hai luồng đều không có tiền tố, MTP và NTP chính xác '
     'như nhau (56.8%). Chênh lệch chỉ xuất hiện ở y1, x2, y2, nơi NTP được thấy các tọa độ trước. Sai số tuyệt đối trung '
     'bình của MTP là 47.5 bin so với 20.2 của NTP, nghĩa là lỗi của MTP là những *bước nhảy xa* sang tọa độ của một đối '
     'tượng khác chứ không phải lệch một hai bin. Chọn lại mỗi tọa độ trong vùng ±r bin quanh bản nháp MTP bằng điểm của '
     'NTP hầu như không giúp: tỉ lệ ≤ 1 bin chỉ tăng từ 58.8 lên 60.4 ở r = 8. Vì vậy hướng kiểm tra theo loại khối (C4) bị '
     'dừng, và đồ án ưu tiên dạy luồng MTP sinh đúng chuỗi như slow (C2) và đưa sự phụ thuộc vào mạng chính (C3b). Hình 7 tóm tắt phép đo này.')
figure(os.path.join(HERE, 'fig', 'fig12_ntp_mtp.png'),
       'Tỉ lệ tọa độ lệch ≤ 1 bin trên 16 165 khối held-out (teacher-forced). Chấm lại bản nháp MTP trong vùng ±8 bin bằng '
       'xác suất NTP chỉ tăng 1–2 điểm, còn xa mức của NTP khi được thấy tiền tố tọa độ.', 3.3)

h2('Tự chưng cất C2 v1')
table('C2 v1, seed 0: F1@mIoU ×100 trên tập bal, ghép cặp với mô hình gốc',
      ['Tập', 'Mode', 'Gốc', 'Nhãn giả', 'Nhãn thật'],
      [['SROIE', 'fast', '38.1', '41.6 (+3.5)', '61.5 (+23.4)'], ['', 'hybrid', '38.0', '41.7 (+3.7)', '60.6 (+22.6)'],
       ['', 'slow', '66.2', '67.2 (+1.0)', '70.6 (+4.3)'],
       ['HierText', 'fast', '29.5', '30.9 (+1.4)', '18.0 (−11.5)'], ['', 'hybrid', '29.7', '30.9 (+1.3)', '19.7 (−9.9)'],
       ['', 'slow', '46.6', '48.2 (+1.6)', '43.1 (−3.5)'],
       ['DocLayNet', 'fast', '67.1', '73.3 (+6.3)', '70.3 (+3.2)'], ['', 'hybrid', '77.5', '78.9 (+1.4)', '81.0 (+3.5)'],
       ['', 'slow', '79.5', '80.6 (+1.1)', '82.5 (+3.0)'],
       ['Dense200', 'fast', '47.9', '43.8 (−4.1)', '16.5 (−31.3)'], ['', 'hybrid', '62.2', '63.6 (+1.5)', '50.3 (−11.9)'],
       ['', 'slow', '65.4', '69.4 (+4.0)', '55.3 (−10.0)'],
       ['COCO', 'fast', '77.7', '70.8 (−6.9)', '72.7 (−5.1)'], ['', 'hybrid', '77.2', '75.3 (−1.9)', '76.9 (−0.4)'],
       ['', 'slow', '77.4', '77.2 (−0.2)', '78.0 (+0.6)']],
      [1000, 700, 700, 1250, 1250],
      foot='fast/hybrid: trung bình 3 seed giải mã; slow: greedy. Trong ngoặc: chênh lệch so với gốc. Một seed huấn luyện.')
figure(os.path.join(HINH, 'fig5_results.png'),
       'F1@mIoU theo bộ dữ liệu của mô hình gốc, C2 v1 (nhãn giả) và arm đối chứng nhãn thật; trái: fast, phải: slow.', 3.3)
para('Bảng IX và Hình 8 cho kết quả của seed 0. Với nhãn giả, fast tăng trên cả ba bộ OCR/tài liệu (SROIE +3.5, HierText '
     '+1.4, DocLayNet +6.3); hybrid và slow cũng tăng. Tuy nhiên khoảng cách fast-slow gần như giữ nguyên vì slow tăng theo. '
     'Trên ảnh tự nhiên, fast giảm mạnh: COCO −6.9, Dense200 −4.1. Kết quả này vi phạm yêu cầu không được giảm trên COCO.')
para('Arm nhãn thật cho thấy vì sao cần nhãn giả. Fast trên SROIE tăng rất mạnh vì nhãn huấn luyện SROIE có cùng quy ước '
     'dòng với tập eval, nhưng HierText giảm còn 18.0 và Dense200 còn 16.5: mô hình học *kiểu gán nhãn* của từng bộ dữ liệu '
     'thay vì học cách giải mã tốt hơn. Nhãn giả giữ đúng quy ước đầu ra của chính mô hình nên không gây dịch chuyển này. '
     'Arm nhãn thật cũng làm fast trên COCO giảm 5.1 điểm, nghĩa là sự quên đến từ hỗn hợp huấn luyện thiên về OCR chứ '
     'không riêng do nhãn giả.')

h2('Ma trận nhầm lẫn mức box')
para('Với bài toán phát hiện đối tượng, đơn vị đếm là box và ma trận nhầm lẫn có dạng 2×2 như Hình 9: hàng là *thực tế* '
     '(một đối tượng có nhãn, hoặc nền), cột là *dự đoán* (mô hình có sinh box hay không). Các ô được xác định sau bước '
     'ghép một-một ở ngưỡng IoU 0.5 theo (2): TP là box khớp một nhãn; FN là nhãn không có box nào khớp (FN = số nhãn − TP); '
     'FP là box không khớp nhãn nào còn trống, gồm box trùng, ghép lai, lệch và nền (FP = số box − TP). Ô TN không xác định '
     'vì vùng nền có vô số vị trí và kích thước box có thể đặt vào; đây là lý do phát hiện đối tượng dùng P, R và F1 thay '
     'vì accuracy. Hình 9 chuẩn hóa mỗi ô theo số nhãn của tập, nên ô FP vượt 100% nghĩa là số box thừa nhiều hơn cả số '
     'đối tượng thật.')
figure(os.path.join(HINH, 'fig_confusion.png'),
       'Ma trận nhầm lẫn mức box (IoU ≥ 0.5, fast greedy, tập bal) trên SROIE (a) và COCO (b). Mỗi ô ghi số box và tỉ lệ so '
       'với số nhãn; TN không xác định trong bài toán phát hiện.', 3.3)
table('Đếm TP, FP, FN và P, R, F1@0.5 (×100), fast greedy trên tập bal',
      ['Tập', 'Arm', 'TP', 'FP', 'FN', 'P', 'R', 'F1'],
      [['SROIE', 'Gốc', '1788', '2761', '840', '39.3', '68.0', '49.8'], ['', 'Nhãn giả', '2035', '212', '593', '90.6', '77.4', '83.5'],
       ['', 'Nhãn thật', '2294', '119', '334', '95.1', '87.3', '91.0'],
       ['HierText', 'Gốc', '1418', '2231', '803', '38.9', '63.8', '48.3'], ['', 'Nhãn giả', '1456', '337', '765', '81.2', '65.6', '72.5'],
       ['', 'Nhãn thật', '981', '16445', '1240', '5.6', '44.2', '10.0'],
       ['DocLayNet', 'Gốc', '581', '143', '220', '80.2', '72.5', '76.2'], ['', 'Nhãn giả', '621', '126', '180', '83.1', '77.5', '80.2'],
       ['', 'Nhãn thật', '586', '2850', '215', '17.1', '73.2', '27.7'],
       ['Dense200', 'Gốc', '1778', '1887', '2831', '48.5', '38.6', '43.0'], ['', 'Nhãn giả', '1600', '8622', '3009', '15.7', '34.7', '21.6'],
       ['', 'Nhãn thật', '525', '39518', '4084', '1.3', '11.4', '2.4'],
       ['COCO', 'Gốc', '202', '83', '135', '70.9', '59.9', '65.0'], ['', 'Nhãn giả', '131', '20498', '206', '0.6', '38.9', '1.2'],
       ['', 'Nhãn thật', '146', '21816', '191', '0.7', '43.3', '1.3']],
      [800, 750, 500, 600, 500, 450, 450, 450],
      foot='Ghép một-một ở IoU 0.5, F1 gộp (micro) trên toàn bộ box của tập.')
para('Bảng X cho thấy điều mà F1 trung bình che mất. Trên SROIE, mô hình gốc ở chế độ fast sinh 2761 box thừa cho 2628 '
     'nhãn, phần lớn là box trên nền do lặp lại dòng chữ; sau C2 v1 số box thừa còn 212 và TP tăng từ 1788 lên 2035. '
     'HierText giảm FP từ 2231 xuống 337. Như vậy tự chưng cất chủ yếu dạy luồng fast *biết dừng* trên văn bản, đúng như '
     'phân tích lỗi dự đoán. Ngược lại, trên COCO hàng nền bùng nổ: 20 498 FP so với 83 của mô hình gốc, và arm nhãn thật '
     'cũng vậy (21 816 FP). F1 ở Bảng X là F1 gộp, nên vài ảnh bị lặp với hơn một nghìn box chi phối kết quả; F1@mIoU tính '
     'theo từng ảnh nên một ảnh lặp chỉ kéo giảm điểm của chính ảnh đó. Hai cách đọc bổ sung cho nhau: F1@mIoU cho biết '
     'chất lượng điển hình, ma trận nhầm lẫn cho biết loại lỗi và độ nghiêm trọng của các trường hợp hỏng.')

h2('Chẩn đoán hiện tượng quên trên COCO')
figure(os.path.join(HINH, 'fig4_loop.png'),
       'Cùng một ảnh COCO (prompt: orange), giải mã fast greedy. Mô hình gốc trả 2 box rồi kết thúc; C2 v1 lặp box gần toàn '
       'ảnh đến giới hạn 8192 token.', 3.3)
para('Phân tích các dự đoán của v1 cho thấy hai lỗi tách biệt. (1) **Vòng lặp**: 21/200 lượt fast trên COCO (15/50 ảnh) '
     'không bao giờ sinh token kết thúc; sau các box đúng, luồng MTP lặp lại box gần phủ toàn ảnh với y trôi dần (Hình 10) '
     'cho đến 8192 token, khoảng 1365 box mỗi lượt, trong khi mô hình gốc không có lượt nào như vậy. (2) **Trôi phân '
     'phối**: bỏ các ảnh bị lặp, fast vẫn giảm 4.7 điểm trên COCO và 3.0 điểm trên Dense200, còn slow gần như không đổi.')
para('Bản thân nhãn giả sạch, không có câu trả lời lặp. Nguyên nhân hợp lý nhất là phân phối độ dài: 80% đích huấn luyện là '
     'câu trả lời OCR dài (trung vị 374–667 token, đến 184 box), khiến luồng MTP học tiên nghiệm "sau một box luôn còn box '
     'nữa"; khi không còn đối tượng để định vị, tọa độ sụp về toàn ảnh. Phần COCO replay dùng nhãn thật theo thứ tự của bộ '
     'dữ liệu, khác phân phối đầu ra của mô hình, nên neo luồng fast kém. Bộ chọn checkpoint chỉ thấy 10 ảnh COCO và không '
     'đo tỉ lệ lặp nên không phát hiện lỗi. Cả hai arm đều tốt nhất ở các epoch đầu, loss held-out tăng đều sau đó (Hình 11; '
     'arm nhãn giả 2.86 → 3.72 sau 6 epoch) trong khi loss train giảm. Đây là cơ sở của v2.')
figure(os.path.join(HINH, 'fig6_curves.png'),
       'Đường cong huấn luyện C2 v1, seed 0. Loss held-out tính trên nhãn thật nên ưu tiên arm nhãn thật; cả hai arm đạt F1 '
       'held-out cao nhất ở các epoch đầu.', 3.3)

h2('Tự chưng cất C2 v2 (RQ2)')
wide_begin()
table('C2 v2 so với gốc và v1 (seed huấn luyện 0, tập bal, F1@mIoU ×100)',
      ['Tập', 'fast: gốc', 'v1', 'v2', 'hybrid: gốc', 'v1', 'v2', 'slow: gốc', 'v1', 'v2', 'F1@0.95 fast: gốc / v2'],
      [['SROIE', '38.1 (35.2)', '41.6', '39.0 (39.5)', '38.0', '41.7', '39.4', '66.2', '67.2', '66.3', '4.0 / 4.4'],
       ['HierText', '29.5 (29.6)', '30.9', '32.1 (32.1)', '29.7', '30.9', '32.0', '46.6', '48.2', '47.5', '4.4 / 5.4'],
       ['DocLayNet', '67.1 (68.8)', '73.3', '71.6 (72.7)', '77.5', '78.9', '80.2', '79.5', '80.6', '79.9', '34.9 / 37.0'],
       ['Dense200', '47.9 (47.8)', '43.8', '53.6 (53.6)', '62.2', '63.6', '60.3', '65.4', '69.4', '64.6', '22.4 / 25.3'],
       ['COCO', '77.7 (77.3)', '70.8', '76.7 (77.5)', '77.2', '75.3', '78.1', '77.4', '77.2', '78.1', '60.5 / 57.6']],
      [1000, 1050, 600, 1050, 900, 600, 600, 850, 600, 600, 1500],
      foot='fast/hybrid: trung bình 3 seed giải mã, trong ngoặc là greedy; slow: greedy. COCO fast v2: 76.7 ± 1.0 (độ lệch chuẩn giữa 3 seed giải mã).')
wide_end()
para('Bảng XI và Hình 12 so sánh v2 với gốc và v1. So với gốc, v2 tăng fast trên bốn trong năm tập: HierText +2.6, DocLayNet '
     '+4.5, Dense200 +5.7 và SROIE +0.9 (greedy +4.3). F1@0.95 của fast cũng tăng trên bốn tập, tức các box đúng khít hơn. '
     'Hybrid tăng trên HierText (+2.3), DocLayNet (+2.7) và COCO (+0.9). Quan trọng nhất, sự sụt giảm của v1 trên COCO đã '
     'biến mất: fast greedy 77.5 so với 77.3 của gốc (v1: 64.8), fast lấy mẫu 76.7 ± 1.0 so với 77.7, hybrid và slow cao '
     'hơn gốc. Trên Dense200, v1 giảm 4.1 điểm còn v2 tăng 5.7 điểm. Đổi lại, v2 tăng SROIE ít hơn v1 (+0.9 so với +3.5), '
     'và hybrid trên Dense200 giảm 1.9 điểm khi lấy mẫu (greedy lại tăng 2.2), nhiều khả năng là nhiễu giữa các seed. Hình 13 minh họa hai ảnh có mức tăng lớn nhất; chúng cho thấy kiểu lỗi mà v2 sửa (dừng quá sớm hoặc sinh box phủ toàn ảnh) chứ không đại diện cho mức tăng trung bình.')
figure(os.path.join(HERE, 'fig', 'fig8_c2v2.png'),
       'F1@mIoU chế độ fast của mô hình gốc, C2 v1 và C2 v2 (seed 0, trung bình 3 seed giải mã); vạch đen là slow gốc. Khoảng '
       'cách giữa cột và vạch là khoảng cách fast-slow.', 3.3)
table('Khoảng cách slow − fast (F1@mIoU, slow greedy, fast lấy mẫu)',
      ['Tập', 'Gốc', 'C2 v1', 'C2 v2'],
      [['SROIE', '28.1', '25.6', '27.3'], ['HierText', '17.1', '17.3', '15.4'], ['DocLayNet', '12.4', '7.3', '8.3'],
       ['Dense200', '17.5', '25.6', '11.0'], ['COCO', '−0.3', '6.4', '1.4']],
      [1300, 1100, 1100, 1100],
      foot='Khoảng cách nhỏ hơn là tốt hơn.')
para('Bảng XII trả lời trực tiếp câu hỏi nghiên cứu. V2 thu hẹp khoảng cách fast-slow trên SROIE (28.1 → 27.3), HierText '
     '(17.1 → 15.4), DocLayNet (12.4 → 8.3) và Dense200 (17.5 → 11.0). Ở v1, khoảng cách trên HierText không đổi vì slow '
     'tăng theo fast; ở v2, slow gần như giữ nguyên (thay đổi trong khoảng ±1 điểm) nên phần tăng của fast là phần thu hẹp '
     'thật. Số lượt sinh chạm giới hạn 8192 token trên 2250 lượt của mỗi lần đánh giá giảm từ 39 (gốc) xuống 25 (v2; 18 trên '
     'HierText, 7 trên SROIE), trong khi v1 là 90 (39 trên COCO, 27 trên Dense200). Do sinh ít box thừa hơn, thời gian sinh '
     'trung bình của fast trên HierText giảm từ 54 giây xuống 13 giây mỗi ảnh; con số này chỉ mang tính tham khảo vì GPU '
     'dùng chung.')
wide_begin()
figure(os.path.join(HERE, 'fig', 'fig9_qual.png'),
       'Ví dụ định tính, giải mã greedy: nhãn thật (hồng), box đúng ở IoU ≥ 0.5 (xanh) và box thừa (cam). Mỗi hàng là ảnh '
       'có mức tăng F1@0.5 của C2 v2 so với fast gốc lớn nhất trong tập bal (ảnh được chọn, không phải ảnh điển hình). '
       'SROIE: fast gốc dừng sau 3 box, C2 v2 đọc gần đủ hóa đơn như slow. Dense200: fast gốc và cả slow sinh vài box '
       'gần toàn ảnh rồi dừng, C2 v2 tìm được 53/54 viên thuốc.', 6.6)
wide_end()
table('RefCOCOg (umd val, 400 câu): Acc@0.5 / mIoU ×100',
      ['Mode', 'Gốc', 'C2 v2 s0', 'Δ Acc'],
      [['fast', '89.25 / 76.4', '89.25 / 76.8', '0.00'],
       ['hybrid (3 seed)', '91.17 / 79.0', '90.42 / 78.5', '−0.75'],
       ['hybrid greedy', '90.50 / 78.4', '90.50 / 78.4', '0.00'],
       ['slow greedy', '90.50 / 78.7', '90.25 / 78.4', '−0.25']],
      [1300, 1200, 1200, 800],
      foot='Một câu tương ứng 0.25 điểm. Ở chế độ fast ba seed giải mã cho cùng kết quả với greedy.')
para('Trên RefCOCOg (Bảng XIII), chế độ fast, mục tiêu của C2, giữ nguyên Acc@0.5 = 89.25 và mIoU tăng nhẹ; hybrid và slow '
     'chênh 1–3 câu trên 400, trong phạm vi nhiễu. Như vậy v2 seed 0 đạt yêu cầu không quên trên cả COCO lẫn RefCOCOg.')
table('Bộ chọn checkpoint chống quên (D3) qua ba seed huấn luyện',
      ['Seed', 'Epoch', 'fast', 'hybrid', 'Lặp', 'Kết luận'],
      [['0', 'được chọn', '66.1 (65.9)', '69.4 (68.3)', '0', 'Đạt'],
       ['1', '1', '72.7 (72.3)', '73.3 (74.3)', '1', 'Loại: lặp'],
       ['', '2', '71.0 (72.3)', '73.4 (74.3)', '0', 'Loại: −1.3'],
       ['2', '1', '72.4 (72.3)', '74.2 (74.3)', '1', 'Loại: lặp'],
       ['', '2', '71.2 (72.3)', '72.7 (74.3)', '1', 'Loại: cả hai']],
      [550, 800, 1050, 1050, 500, 1000],
      foot='F1@mIoU greedy trên ảnh COCO held-out, trong ngoặc là mô hình gốc trên cùng tập ảnh. Seed 0 được kiểm tra trên tập held-out lớn hơn nên mốc gốc khác.')
para('Bảng XIV cho thấy điểm yếu của v2: độ ổn định giữa các seed huấn luyện. Chỉ seed 0 vượt qua bộ chọn checkpoint; seed '
     '1 và 2 trượt với biên độ cỡ một ảnh (fast thấp hơn gốc 1.1–1.3 điểm, hoặc một ảnh bị lặp trên 30 ảnh). Quy tắc được '
     'giữ nguyên cho cả ba seed để không chọn kết quả theo ý muốn, nên hai seed này không được đánh giá đầy đủ. Kết quả C2 '
     'v2 vì vậy là kết quả của một seed huấn luyện.')

h2('Head tọa độ phụ thuộc C3 (RQ3)')
table('C3 trên 16 165 khối held-out: mIoU / hit@0.95 / tỉ lệ ghép lai (×100)',
      ['Tập', 'Gốc (MTP)', 'C3 v1 free', 'C3 v2 free'],
      [['SROIE', '75.4 / 9.3 / 0.0', '78.2 / 8.9 / 0.0', '78.1 / 9.5 / 0.0'],
       ['HierText', '61.8 / 6.8 / 0.0', '62.1 / 6.3 / 0.0', '61.8 / 6.5 / 0.0'],
       ['DocLayNet', '78.7 / 45.5 / 1.8', '78.3 / 45.4 / 2.3', '77.7 / 45.2 / 2.0'],
       ['COCO', '38.9 / 11.6 / 3.6', '37.9 / 11.5 / 3.8', '37.7 / 10.7 / 3.9'],
       ['Tất cả', '64.6 / 13.4 / 0.6', '65.2 / 13.0 / 0.7', '64.9 / 13.1 / 0.7']],
      [1000, 1300, 1300, 1300],
      foot='free: head dùng tọa độ chính nó vừa đoán; cột gốc dùng cùng thứ tự tọa độ với head.')
para('Bảng XV cho kết quả âm của C3. Head v1 chỉ tăng mIoU 0.6 điểm, head v2 có cross-attention tới ảnh còn tăng ít hơn '
     '(+0.3); hit@0.95 giảm nhẹ và COCO giảm 1.2 điểm. Tách theo khoảng cách giữa bản nháp và đích (Hình 14) cho thấy cùng một mẫu ở '
     'cả hai phiên bản: head giúp các khối lệch xa (mIoU 11.9 → 17.4, chiếm 29% số khối) nhưng làm hỏng các khối gần đúng '
     '(88.8 → 87.5, 44%) và trung bình (80.1 → 78.9, 27%). Kết hợp với Bảng VIII (NTP của mạng chính đạt 68.9 so với 64.1 '
     'của MTP), kết luận cho RQ3 là: một head nhỏ trên đặc trưng đóng băng không tái tạo được thông tin mà mạng chính có '
     'được khi thấy tiền tố tọa độ; sự phụ thuộc phải nằm trong mạng chính. Đây là động lực của C3b.')
figure(os.path.join(HERE, 'fig', 'fig13_c3_class.png'),
       'mIoU của head C3 v2 so với MTP gốc theo nhóm khối, xếp theo khoảng cách giữa bản nháp gốc và đích. Head chỉ giúp '
       'các khối lệch xa và làm giảm các khối vốn đã gần đúng.', 3.3)

h2('Tinh chỉnh khối box C3b')
table('C3b seed 0: theo dõi held-out khi huấn luyện (40 ảnh, fast greedy, ×100)',
      ['Epoch', 'Loss', 'F1@mIoU', 'F1@0.95', 'SROIE', 'HierText', 'DocLayNet', 'COCO'],
      [['1', '0.631', '61.49', '33.90', '47.8', '32.6', '76.2', '89.4'],
       ['2 (lưu)', '0.354', '61.70', '34.39', '48.0', '33.2', '76.2', '89.4'],
       ['3', '0.323', '61.86', '34.55', '48.7', '33.1', '76.2', '89.4']],
      [700, 550, 700, 650, 550, 650, 700, 550],
      foot='Theo dõi trong lúc huấn luyện, chưa phải so sánh ghép cặp với mô hình gốc trên tập bal.')
para('C3b được huấn luyện 3 epoch trên pool 1000 ảnh của C2 v2, mất 3.9 giờ kể cả thời gian chờ VRAM, đỉnh 9.7 GB, không '
     'có lỗi. Smoke test xác nhận loss ở bước 0 bằng đúng loss của mô hình gốc (cổng đóng) và adapter nạp lại chính xác. '
     'Ở các bước cuối, lượt tinh chỉnh sửa đúng khoảng 59% tọa độ bị làm hỏng kiểu jump (box ghép lai) và 54% kiểu jitter, '
     'đồng thời giữ nguyên khoảng 97% bản nháp sạch, tức là không làm hỏng các khối vốn đã đúng như head C3. F1@mIoU '
     'held-out tăng đều qua các epoch (Bảng XVI), F1@0.95 tăng từ 33.9 lên 34.6. Phép kiểm tra teacher-forced so sánh bản '
     'nháp với bản đã tinh chỉnh và đánh giá ghép cặp đầy đủ trên tập bal chưa hoàn tất khi kết thúc đồ án, nên lợi ích '
     'của C3b so với mô hình gốc chưa được khẳng định.')

# ----------------------------------------------------------------- IX
h1('Thảo luận')
h2('Trả lời các câu hỏi nghiên cứu')
bullets([
 '**RQ1.** Giải mã song song thua ở bố cục thẳng hàng chủ yếu vì luồng MTP sinh sai *tập* box: lặp dòng chữ, box trên '
 'nền và bỏ sót, cộng với đọc sai chữ. Box ghép lai và lỗi lệch vài bin chỉ đóng góp dưới 1 và dưới 3 điểm. Ở mức tọa '
 'độ, lỗi của MTP là bước nhảy xa sang đối tượng khác, xuất hiện ở các tọa độ mà NTP được thấy tiền tố. Vì MTP sai một '
 'cách tự tin trên chữ, điều kiện fallback của hybrid hiếm khi kích hoạt, giải thích vì sao hybrid ≈ fast trên OCR.',
 '**RQ2.** Có, một phần. Tự chưng cất không cần nhãn (C2 v2) thu hẹp khoảng cách trên bốn tập và giữ nguyên COCO và '
 'RefCOCOg, nhưng mức thu hẹp trên SROIE nhỏ, và kết quả chỉ đạt ở một trong ba seed huấn luyện. So sánh với arm nhãn '
 'thật cho thấy nhãn tự sinh tốt hơn nhãn của bộ dữ liệu cho mục tiêu này, vì nó không kéo mô hình về quy ước gán nhãn '
 'của từng bộ.',
 '**RQ3.** Sự phụ thuộc giữa các tọa độ không học được trong một head nhỏ trên đặc trưng đóng băng (hai kết quả âm). '
 'C3b đặt sự phụ thuộc vào mạng chính và huấn luyện ổn định, nhưng cần đánh giá ghép cặp để kết luận.',
])
h2('Mức độ đạt mục tiêu')
para('Đề cương đặt mục tiêu ít nhất hai đóng góp có huấn luyện, cho kết quả tốt hơn checkpoint gốc theo giao thức ghép '
     'cặp. Đồ án đạt được một đóng góp có kết quả dương (C2 v2, seed 0), một đóng góp có kết quả âm có chẩn đoán (C3) và '
     'một đóng góp đã huấn luyện xong nhưng chưa đánh giá đủ (C3b). Box-GRPO (C1) chưa được bắt đầu; hướng kiểm tra theo '
     'loại khối (C4) bị dừng có lý do sau phép đo ở Bảng VIII. Yêu cầu không quên được giữ ở mọi kết quả được báo cáo là '
     'dương.')
h2('Hạn chế')
bullets([
 '**Thống kê.** Mọi kết quả huấn luyện có một seed được đánh giá đầy đủ, trên 50 ảnh mỗi bộ. Các chênh lệch dưới khoảng '
 '1.5 điểm, cỡ độ lệch giữa các seed giải mã, chưa đủ tin cậy.',
 '**Độ ổn định của C2 v2.** Hai trong ba seed huấn luyện trượt bộ chọn checkpoint với biên độ cỡ một ảnh; cần một tập '
 'kiểm tra COCO lớn hơn hoặc số hạng KL tới mô hình gốc (D4).',
 '**Tài nguyên.** GPU dùng chung khiến mỗi epoch huấn luyện mất 1.1–2.3 giờ và mỗi lần đánh giá đầy đủ (2250 lượt sinh) '
 'mất 7–26 giờ; nhiều đánh giá phụ phải bỏ khi kết thúc đồ án. Số đo tốc độ chỉ so tương đối trong cùng một lần chạy.',
 '**So với bài báo.** Bài báo đo trên H100, bf16, toàn bộ tập; đồ án dùng fp16 trên tập con nên chỉ so xu hướng. Số COCO '
 'của tập con không so được với Bảng 12 của bài báo.',
])

# ----------------------------------------------------------------- X
h1('Kết luận và hướng phát triển')
para('Đồ án đã tái hiện LocateAnything-3B trên phần cứng không được hỗ trợ chính thức, xây dựng quy trình đánh giá ghép cặp '
     'và hạ tầng huấn luyện LoRA chịu được sự cố trên GPU dùng chung. Phân tích lỗi chỉ ra rằng khoảng cách fast-slow chủ '
     'yếu do box trên nền, box lặp và bỏ sót, chứ không do box ghép lai hay lệch vài bin. Tự chưng cất từ chính chế độ slow '
     'cải thiện fast trên văn bản, tài liệu và cảnh dày đặc mà không cần nhãn người; phiên bản v2 khắc phục được vòng lặp '
     'và sự quên của v1 ở seed 0. Head tọa độ phụ thuộc trên đặc trưng đóng băng không hiệu quả, và lý do đó dẫn tới thiết '
     'kế C3b.')
para('Hướng tiếp theo: (i) đánh giá ghép cặp C3b trên tập bal và RefCOCOg, kết hợp C3b với adapter C2 v2; (ii) làm C2 v2 ổn '
     'định qua các seed bằng KL tới mô hình gốc trên ảnh tự nhiên và tập kiểm tra COCO lớn hơn; (iii) Box-GRPO (C1) dựa '
     'trên GRPO [@grpo], với phần thưởng IoU sau khi ghép Hungarian [@hungarian] tính riêng cho từng khối, để phạt trực tiếp '
     'box trên nền và vòng lặp trong chế độ fast; (iv) chạy lại trên toàn bộ tập khi có GPU riêng.')

p = d.add_paragraph('Tài liệu tham khảo', style='Heading 5')
for k in ORDER:
    d.add_paragraph(REFS[k], style='references')
unused = [k for k in REFS if k not in ORDER]
print('unused refs:', unused)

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
