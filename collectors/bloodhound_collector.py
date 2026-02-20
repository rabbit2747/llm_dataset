#!/usr/bin/env python3
"""
BloodHound Collector - AD attack paths and techniques
"""

import json
import re
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
RAW_DIR = BASE_DIR / "01_raw_data" / "BloodHound"
SFT_DIR = BASE_DIR / "03_sft_dataset"

def generate_sft_from_file(filepath: Path) -> list:
    sft_pairs = []
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
    except:
        return []
    
    if len(content) < 200:
        return []
    
    # Extract title
    match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
    title = match.group(1).strip() if match else filepath.stem.replace('-', ' ').title()
    
    # Skip non-content
    if any(p in filepath.stem.lower() for p in ['readme', 'license', 'changelog', 'contributing']):
        return []
    
    # Clean content
    content_clean = re.sub(r'\n{3,}', '\n\n', content).strip()
    
    if len(content_clean) > 300:
        output = content_clean[:2500]
        if len(content_clean) > 2500:
            output += "\n\n[... BloodHound 문서 참조]"
        
        sft_pairs.append({
            'instruction': f"BloodHound: {title}에 대해 설명해줘.",
            'input': '',
            'output': output,
            'source': 'bloodhound'
        })
    
    # Code blocks
    code_blocks = re.findall(r'```(\w+)?\n(.*?)```', content, re.DOTALL)
    for lang, code in code_blocks[:3]:
        code = code.strip()
        if 30 < len(code) < 2000:
            sft_pairs.append({
                'instruction': f"BloodHound {title} 관련 코드 예시는?",
                'input': '',
                'output': f"```{lang or 'cypher'}\n{code}\n```",
                'source': 'bloodhound'
            })
    
    return sft_pairs

def main():
    print("=" * 60)
    print("BloodHound Collector")
    print("=" * 60)
    
    if not RAW_DIR.exists():
        print(f"[!] Not found: {RAW_DIR}")
        return 1
    
    md_files = list(RAW_DIR.rglob("*.md"))
    print(f"\n[*] Found {len(md_files)} markdown files")
    
    all_sft = []
    for f in md_files:
        all_sft.extend(generate_sft_from_file(f))
    
    print(f"[*] Generated {len(all_sft)} SFT pairs")
    
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    sft_path = SFT_DIR / "bloodhound_sft.jsonl"
    
    with open(sft_path, 'w', encoding='utf-8') as f:
        for pair in all_sft:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    
    print(f"[+] Saved to {sft_path}")
    return 0

if __name__ == '__main__':
    exit(main())
