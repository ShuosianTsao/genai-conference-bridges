# 生成式 AI 論文的合作網絡由誰跨越會議邊界？

[閱讀互動報告](https://shuosiantsao.github.io/genai-conference-bridges/) · [六頁簡報](docs/downloads/conference-bridges.pdf) · [四人講稿](docs/downloads/four-person-speaking-script.docx) · [下載資料與重現程式](docs/downloads/research-data.zip)

J 組以 DBLP 於 2026 年 12 月 4 日的書目快照，分析 ACL、CHI、EDM、LAK 在 2022–2026 年的生成式 AI 研究。12 月 6 日補查 GPT、GPTs 及生成式預訓練的標題拼法與作者 PID。納入 2,739 篇論文，涵蓋 12,503 位作者與 61,710 條不重複合著邊。EDM 2026 在這次 DBLP 快照中缺漏。

## 研究問題

- **RQ1　誰在最多會議發表？** 178 人跨會議。Tanja Käser 在四個會議均有論文，Kenneth R. Koedinger 與 John C. Stamper 各涵蓋三個會議。
- **RQ2　誰連起最多組跨會議合作者？** Dakuo Wang 形成 678 組跨會議開放楔形。限定 2022–2025 年時，Ting-Hao “Kenneth” Huang 以 165 組居首。
- **RQ3　跨界發表與合著橋接集中程度如何？** 依兩項指標各自排序，前十人占會議配對 10.2%（19/187），占橋接組合 30.7%（3,154/10,276）。團隊人數與發表量會影響組合數。

## 重算及預覽

GitHub Pages 從 main 分支的 docs 目錄發布。使用 Python 3.12，將資料包解壓到暫存目錄。封存的查詢、回應和軌別索引可供重現。analysis 內的 Python 程式與 ZIP 中的 code 版本一致。

```sh
python -m zipfile -e docs/downloads/research-data.zip replay
python -m pip install -r analysis/requirements.txt
python replay/code/retrieve.py
python replay/code/screen.py
python replay/code/decisions.py
python replay/code/analyze.py
python -m http.server 8000 --directory docs
```

核對 replay/code/analysis_data/summary.json 和 replay/code/report_data.json。資料包附欄位字典與 SHA256SUMS。網頁讀取 docs/report_data.json，更新資料時須同步重建下載檔與簡報。

[老師的 DNA 17 題目](https://sna-studio-course-tw.cs-lee.chatgpt.site/cases#dna-dblp-coauthor) · [DBLP RDF](https://sparql.dblp.org/) · [DBLP 資料授權](https://dblp.org/faq/1474679) · [EDM 2026 論文集](https://educationaldatamining.org/EDM2026/proceedings/)
