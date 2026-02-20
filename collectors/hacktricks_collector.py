#!/usr/bin/env python3
"""
HackTricks Data Collector
Extracts pentesting knowledge from HackTricks markdown files
"""

import json
import os
import re
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).parent.parent
RAW_DIR = BASE_DIR / "01_raw_data" / "hacktricks"
SFT_DIR = BASE_DIR / "03_sft_dataset"

def clean_markdown(text: str) -> str:
    """Clean markdown formatting for output"""
    # Remove gitbook hints
    text = re.sub(r'{% hint.*?%}.*?{% endhint %}', '', text, flags=re.DOTALL)
    # Remove gitbook embeds
    text = re.sub(r'{% embed.*?%}', '', text)
    # Remove excessive newlines
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def extract_title(content: str, filepath: Path) -> str:
    """Extract title from markdown content"""
    # Try first H1
    match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
    if match:
        return match.group(1).strip()
    # Fallback to filename
    return filepath.stem.replace('-', ' ').replace('_', ' ').title()

def extract_sections(content: str) -> list:
    """Extract H2/H3 sections from markdown"""
    sections = []
    pattern = r'^(#{2,3})\s+(.+?)\n(.*?)(?=^#{2,3}\s|\Z)'
    
    for match in re.finditer(pattern, content, re.MULTILINE | re.DOTALL):
        level = len(match.group(1))
        title = match.group(2).strip()
        body = clean_markdown(match.group(3))
        
        if len(body) > 100:  # Skip empty/tiny sections
            sections.append({
                'level': level,
                'title': title,
                'content': body[:3000]  # Limit size
            })
    
    return sections

def generate_sft_from_file(filepath: Path) -> list:
    """Generate SFT pairs from a single markdown file"""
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
    
    # Determine category from path
    parts = rel_path.parts
    category = parts[0] if parts else 'general'
    
    # Skip non-technical files
    skip_patterns = ['readme', 'contributing', 'license', 'changelog']
    if any(p in filepath.stem.lower() for p in skip_patterns):
        return []
    
    # Main topic explanation
    cleaned_content = clean_markdown(content)
    if len(cleaned_content) > 500:
        # Truncate for reasonable output
        output_text = cleaned_content[:2500]
        if len(cleaned_content) > 2500:
            output_text += "\n\n[... 추가 내용은 HackTricks 참조]"
        
        sft_pairs.append({
            'instruction': f"{title}에 대해 설명해줘.",
            'input': '',
            'output': output_text,
            'source': 'hacktricks',
            'category': category
        })
    
    # Extract code blocks for specific techniques
    code_blocks = re.findall(r'```(\w+)?\n(.*?)```', content, re.DOTALL)
    for lang, code in code_blocks[:5]:  # Max 5 per file
        code = code.strip()
        if len(code) > 50 and len(code) < 2000:
            lang_name = lang if lang else 'shell'
            sft_pairs.append({
                'instruction': f"{title} 관련 {lang_name} 코드/명령어 예시를 보여줘.",
                'input': '',
                'output': f"```{lang_name}\n{code}\n```",
                'source': 'hacktricks',
                'category': category
            })
    
    # Section-based Q&A
    sections = extract_sections(content)
    for section in sections[:3]:  # Max 3 sections per file
        sft_pairs.append({
            'instruction': f"{title}에서 {section['title']}에 대해 설명해줘.",
            'input': '',
            'output': section['content'],
            'source': 'hacktricks',
            'category': category
        })
    
    return sft_pairs

def main():
    print("=" * 60)
    print("HackTricks Data Collector")
    print("=" * 60)
    
    if not RAW_DIR.exists():
        print(f"[!] Raw data not found at {RAW_DIR}")
        print("[*] Please clone first:")
        print("    git clone --depth 1 https://github.com/HackTricks-wiki/hacktricks.git")
        return 1
    
    # Find all markdown files
    md_files = list(RAW_DIR.rglob("*.md"))
    print(f"\n[*] Found {len(md_files)} markdown files")
    
    all_sft = []
    processed = 0
    
    for filepath in md_files:
        sft_pairs = generate_sft_from_file(filepath)
        all_sft.extend(sft_pairs)
        processed += 1
        
        if processed % 100 == 0:
            print(f"    Processed {processed}/{len(md_files)} files...")
    
    print(f"\n[*] Generated {len(all_sft)} SFT pairs from {processed} files")
    
    # Save
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    sft_path = SFT_DIR / "hacktricks_sft.jsonl"
    
    with open(sft_path, 'w', encoding='utf-8') as f:
        for pair in all_sft:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    
    print(f"[+] Saved to {sft_path}")
    
    # Category breakdown
    categories = {}
    for pair in all_sft:
        cat = pair.get('category', 'unknown')
        categories[cat] = categories.get(cat, 0) + 1
    
    print("\n[*] Category breakdown:")
    for cat, count in sorted(categories.items(), key=lambda x: -x[1])[:10]:
        print(f"    {cat}: {count}")
    
    return 0

if __name__ == '__main__':
    exit(main())
