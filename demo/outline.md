# 论文骨架（来自解析器的章节树，已剔除伪标题）

- **Abstract** · `sec-abstract` · abstract · p1 · 1196 字符 · 1 块
- **High throughput analysis of rare nanoparticles with deep-enhanced sensitivity via unsupervised denoising** · `sec-title` · title · p1-2 · 5101 字符 · 11 块
- **Results** · `sec-1` · results · p2 · 0 字符 · 0 块
  - **Apparatus and denoising workﬂow for DNM** · `sec-2` · subsection · p2-3 · 7230 字符 · 12 块
  - **Assessment of a 1D denoising method for nanoparticle analysis** · `sec-3` · subsection · p3-5 · 8020 字符 · 13 块
  - **Benchmarking the sensitivity, throughput, and scalability of DNM** · `sec-4` · subsection · p5-6 · 7547 字符 · 10 块
  - **Detecting rare EVs in serum** · `sec-5` · subsection · p6-7 · 7729 字符 · 9 块
- **Discussion** · `sec-6` · discussion · p7-8 · 1525 字符 · 11 块
- **Methods** · `sec-10` · methods · p9 · 0 字符 · 0 块
  - **Ethical Statement** · `sec-11` · subsection · p9 · 545 字符 · 1 块
  - **Measurement systems** · `sec-12` · subsection · p9 · 2166 字符 · 5 块
  - **Data analysis workﬂow and gating strategy** · `sec-13` · subsection · p9-11 · 3127 字符 · 37 块
  - **Sample preparation** · `sec-14` · subsection · p11 · 3650 字符 · 6 块
  - **Staining of EVs with antibodies** · `sec-15` · subsection · p11 · 993 字符 · 1 块
  - **Experimental procedure for denoising** · `sec-16` · subsection · p11 · 510 字符 · 1 块
  - **Model architectures and training process** · `sec-17` · subsection · p11-12 · 2751 字符 · 5 块
  - **Evaluation metrics** · `sec-18` · subsection · p12 · 1243 字符 · 17 块
  - **Use of LLM** · `sec-19` · subsection · p12 · 258 字符 · 1 块
  - **Reporting summary** · `sec-20` · subsection · p12 · 117 字符 · 1 块
- **Data availability** · `sec-21` · data_availability · p12 · 815 字符 · 2 块
- **Code availability** · `sec-22` · code_availability · p12 · 126 字符 · 1 块
- **References** · `sec-23` · references · p12-13 · 10216 字符 · 3 块
- **Acknowledgements** · `sec-24` · acknowledgements · p13-14 · 1013 字符 · 4 块
- **Competing interests** · `sec-25` · competing_interests · p14 · 421 字符 · 1 块
- **Additional information** · `sec-26` · additional_info · p14 · 1693 字符 · 7 块

## 被剔除的伪标题

| id | 标题 | 页 | 理由 |
|-|-|-|-|
| `sec-7` | Background + 3×S.D. (Free antibody) | p8 | 文字形如图内标签/句子碎片（pattern ^(background|noise|signal|count|time)\b.*[()×]） |
| `sec-8` | Background + 3×S.D. (PBS) | p8 | 文字形如图内标签/句子碎片（pattern ^(background|noise|signal|count|time)\b.*[()×]） |
| `sec-9` | integrate new data modalities, such as Raman spectroscopy52 | p8 | 以小写字母开头：是句子的续写，不是标题 |