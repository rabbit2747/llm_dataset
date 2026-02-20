#!/usr/bin/env python3
"""
SecLists Collector - Extract documentation, not wordlists
"""

import json
import re
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
RAW_DIR = BASE_DIR / "01_raw_data" / "SecLists"
SFT_DIR = BASE_DIR / "03_sft_dataset"

def generate_sft_from_file(filepath: Path) -> list:
    sft_pairs = []
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
    except:
        return []
    
    if len(content) < 300:
        return []
    
    # Extract title
    match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
    title = match.group(1).strip() if match else filepath.stem.replace('-', ' ').title()
    
    rel_path = filepath.relative_to(RAW_DIR)
    category = rel_path.parts[0] if rel_path.parts else 'general'
    
    # Clean
    content_clean = re.sub(r'\n{3,}', '\n\n', content).strip()
    
    if len(content_clean) > 400:
        output = content_clean[:2500]
        
        sft_pairs.append({
            'instruction': f"SecLists {category}: {title}에 대해 설명해줘.",
            'input': '',
            'output': output,
            'source': 'seclists',
            'category': category
        })
    
    return sft_pairs

def main():
    print("=" * 60)
    print("SecLists Collector")
    print("=" * 60)
    
    if not RAW_DIR.exists():
        print(f"[!] Not found: {RAW_DIR}")
        return 1
    
    # Only markdown and text documentation, skip wordlists
    md_files = list(RAW_DIR.rglob("*.md"))
    md_files = [f for f in md_files if f.stat().st_size < 100000]  # Skip large files
    
    print(f"\n[*] Found {len(md_files)} markdown files (< 100KB)")
    
    all_sft = []
    for f in md_files:
        all_sft.extend(generate_sft_from_file(f))
    
    print(f"[*] Generated {len(all_sft)} SFT pairs")
    
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    sft_path = SFT_DIR / "seclists_sft.jsonl"
    
    with open(sft_path, 'w', encoding='utf-8') as f:
        for pair in all_sft:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    
    print(f"[+] Saved to {sft_path}")
    return 0

if __name__ == '__main__':
    exit(main())
