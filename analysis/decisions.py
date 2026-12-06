"""Document title screening rules and targeted manual decisions."""
import json
import re
from collections import Counter

from retrieve import ROOT, fetch_people
from screen import normal

# Explicit generative modeling/usage signals accepted outside the narrow title set.
EXTENDED = re.compile(
    r'\b(?:generative[- ]pre[- ]?train(?:ing|ed)|diffusion[- ]models?|denoising[- ]diffusion|latent[- ]diffusion|generative[- ]adversarial[- ]networks?'
    r'|text[- ]to[- ](?:image|video|3d|music)|(?:image|video|code|text|music)[- ]generation'
    r'|retrieval[- ]augmented[- ]generation|instruction[- ]tuning|in[- ]context[- ]learning'
    r'|chain[- ]of[- ]thought|ai[- ](?:image[- ]generators?|(?:co[- ]?)?writ\w+|assisted[- ]writing)'
    r'|(?:autoregressive|causal|generative(?:[- ]pretrained)?)[- ]language[- ]models?)\b',
    re.I,
)
# Title audit of boundary cases; these are exceptions to the automatic gates.
REVIEW_INCLUDE = {
    'conf/chi/0002LY22': '明指語言模型與共同寫作。',
    'conf/chi/AshbyWKSF23': '用語言模型生成遊戲任務與對話。',
    'conf/chi/JakeschBBZN23': '語言模型作為共同寫作者。',
    'conf/chi/MirowskiMPE23': '用語言模型共同撰寫劇本。',
    'conf/chi/DhillonMLGZR24': '研究使用語言模型協同寫作。',
    'conf/chi/AlmedaZKRH24': '以提示詞生成 AI 藝術的工作流程。',
    'conf/chi/HeNH25': '研究人類以提示詞引導模型進行資料標註。',
    'conf/chi/RezaABP25': '提示工程用於生成教育內容。',
    'conf/chi/LiZZSS26': '利用音訊語言模型生成日誌敘事。',
    'conf/chi/LiuZSLWC26': '研究使用對話語言模型的互動。',
    'conf/lak/WeiSC26': '小型語言模型生成問題。',
}
REVIEW_EXCLUDE = {
    'conf/chi/BaumlerD26': '標題指出預測文字建議，無法確認使用本研究界定的生成式模型。',
}
GENERIC_VLM = re.compile(r'\b(?:vlms?|vision[- ]language[- ]models?)\b')
STRONG_NARROW = re.compile(
    r'\b(?:large(?:[- ]scale)?(?:[- ]pretrained)?[- ]language[- ]models?|llms?|mllms?|sllms?|'
    r'multimodal[- ]large[- ]language[- ]models?)\b')
GENERATIVE_CONTEXT = re.compile(r'\b(?:generat\w*|decoding|autoregressive|prompt\w*|caption\w*|chat\w*)\b')

def decision(p):
    if p['key'] in REVIEW_EXCLUDE:
        return 'manual_exclude',REVIEW_EXCLUDE[p['key']]
    if p['flag'] != 'candidate':
        return p['flag'],''
    t = normal(p['title'])
    vision_only = (p['narrow'] and p['hits'][0]=='大型語言模型' and
                   not STRONG_NARROW.search(t) and GENERIC_VLM.search(t) and
                   not any(c in p['hits'] for c in ('生成式 AI／模型','指名生成模型')))
    if p['narrow'] and not vision_only:
        return 'narrow','明確指涉生成式 AI、大型語言模型或具名生成模型。'
    if EXTENDED.search(t) or (vision_only and GENERATIVE_CONTEXT.search(t)):
        return 'extended','命中明確生成任務、方法或使用情境。'
    if p['key'] in REVIEW_INCLUDE:
        return 'manual_include',REVIEW_INCLUDE[p['key']]
    return 'ambiguous','僅命中較廣詞彙，標題缺少足夠生成式線索。'

if __name__=='__main__':
    inputs = json.loads((ROOT/'screened.json').read_text())
    for p in inputs:
        p['decision'],p['reason'] = decision(p)
    (ROOT/'decisions.json').write_text(json.dumps(inputs,ensure_ascii=False))
    keep = [p for p in inputs if p['decision'] in ('narrow','extended','manual_include')]
    print(Counter(p['decision'] for p in inputs),flush=True)
    # Keep the original batch boundaries so that archived SPARQL responses replay offline.
    supplement = json.loads((ROOT / 'supplement.json').read_text())['results']['bindings']
    extra = [{k: field['value'] for k, field in row.items()} for row in supplement]
    extra_keys = {row['s'].split('/rec/', 1)[1] for row in extra}
    kept_keys = {p['key'] for p in keep}
    found = fetch_people(kept_keys - extra_keys)
    found.extend(row for row in extra if row['s'].split('/rec/', 1)[1] in kept_keys)
    (ROOT/'byline.json').write_text(json.dumps(found,ensure_ascii=False))
    print('bylines',len(found),'papers',len({r['s'] for r in found}),flush=True)
