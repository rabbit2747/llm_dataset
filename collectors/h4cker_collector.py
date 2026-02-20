#!/usr/bin/env python3
"""
h4cker (The Art of Hacking) Collector
Extracts pentesting and security knowledge
"""

import json
import re
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
RAW_DIR = BASE_DIR / "01_raw_data" / "h4cker"
SFT_DIR = BASE_DIR / "03_sft_dataset"

def clean_markdown(text: str) -> str:
    """Clean markdown for output"""
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def extract_title(content: str, filepath: Path) -> str:
    """Extract title from markdown"""
    match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
    if match:
        return match.group(1).strip()
    return filepath.stem.replace('-', ' ').replace('_', ' ').title()

def generate_sft_from_file(filepath: Path) -> list:
    """Generate SFT pairs from markdown file"""
    sft_pairs = []
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
    except:
        return []
    
    if len(content) < 200:
        return []
    
    title = extract_title(content, filepath)
    rel_path = filepath.relative_to(RAW_DIR)
    
    # Skip non-content files
    skip_patterns = ['readme', 'contributing', 'license', 'index', 'template']
    if any(p in filepath.stem.lower() for p in skip_patterns):
        return []
    
    # Determine category from path
    parts = rel_path.parts
    category = parts[0] if parts else 'general'
    
    # Main topic
    cleaned = clean_markdown(content)
    if len(cleaned) > 300:
        output = cleaned[:2500]
        if len(cleaned) > 2500:
            output += "\n\n[... 추가 내용은 h4cker 참조]"
        
        sft_pairs.append({
            'instruction': f"{title}에 대해 설명해줘.",
            'input': '',
            'output': output,
            'source': 'h4cker',
            'category': category
        })
    
    # Extract code blocks
    code_blocks = re.findall(r'```(\w+)?\n(.*?)```', content, re.DOTALL)
    for lang, code in code_blocks[:3]:
        code = code.strip()
        if len(code) > 30 and len(code) < 2000:
            lang_name = lang if lang else 'bash'
            sft_pairs.append({
                'instruction': f"{title} 관련 {lang_name} 예시 코드는?",
                'input': '',
                'output': f"```{lang_name}\n{code}\n```",
                'source': 'h4cker',
                'category': category
            })
    
    # H2 sections
    sections = re.findall(r'^##\s+(.+?)\n(.*?)(?=^##\s|\Z)', content, re.MULTILINE | re.DOTALL)
    for section_title, section_content in sections[:2]:
        section_content = clean_markdown(section_content)
        if len(section_content) > 100:
            sft_pairs.append({
                'instruction': f"{title}에서 {section_title.strip()}에 대해 설명해줘.",
                'input': '',
                'output': section_content[:2000],
                'source': 'h4cker',
                'category': category
            })
    
    return sft_pairs

def main():
    print("=" * 60)
    print("h4cker (The Art of Hacking) Collector")
    print("=" * 60)
    
    if not RAW_DIR.exists():
        print(f"[!] Raw data not found at {RAW_DIR}")
        return 1
    
    md_files = list(RAW_DIR.rglob("*.md"))
    print(f"\n[*] Found {len(md_files)} markdown files")
    
    all_sft = []
    processed = 0
    
    for filepath in md_files:
        sft_pairs = generate_sft_from_file(filepath)
        all_sft.extend(sft_pairs)
        processed += 1
        
        if processed % 100 == 0:
            print(f"    Processed {processed}/{len(md_files)}...")
    
    print(f"\n[*] Generated {len(all_sft)} SFT pairs")
    
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    sft_path = SFT_DIR / "h4cker_sft.jsonl"
    
    with open(sft_path, 'w', encoding='utf-8') as f:
        for pair in all_sft:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    
    print(f"[+] Saved to {sft_path}")
    
    # Category breakdown
    cats = {}
    for pair in all_sft:
        c = pair.get('category', 'unknown')
        cats[c] = cats.get(c, 0) + 1
    
    print("\n[*] Top categories:")
    for c, count in sorted(cats.items(), key=lambda x: -x[1])[:10]:
        print(f"    {c}: {count}")
    
    return 0

if __name__ == '__main__':
    exit(main())
