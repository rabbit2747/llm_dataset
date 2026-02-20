#!/usr/bin/env python3
"""
PayloadsAllTheThings Collector
Extracts attack payloads and techniques
"""

import json
import re
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).parent.parent
RAW_DIR = BASE_DIR / "01_raw_data" / "PayloadsAllTheThings"
SFT_DIR = BASE_DIR / "03_sft_dataset"

# Attack type mappings
ATTACK_TYPES = {
    'SQL Injection': 'sqli',
    'XSS': 'xss',
    'XXE': 'xxe',
    'SSRF': 'ssrf',
    'SSTI': 'ssti',
    'Command Injection': 'cmdi',
    'File Inclusion': 'lfi_rfi',
    'Insecure Deserialization': 'deserialization',
    'CSRF': 'csrf',
    'IDOR': 'idor',
    'Upload Insecure Files': 'file_upload',
    'NoSQL Injection': 'nosqli',
    'GraphQL Injection': 'graphql',
    'LDAP Injection': 'ldapi',
    'Race Condition': 'race_condition',
    'Open Redirect': 'open_redirect',
    'Web Cache Deception': 'cache_poisoning',
}

def extract_payloads(content: str) -> list:
    """Extract payload examples from markdown"""
    payloads = []
    
    # Code blocks
    for match in re.finditer(r'```(\w+)?\n(.*?)```', content, re.DOTALL):
        lang = match.group(1) or ''
        code = match.group(2).strip()
        if len(code) > 10 and len(code) < 3000:
            payloads.append({'type': 'code', 'lang': lang, 'content': code})
    
    # Inline code that looks like payloads
    for match in re.finditer(r'`([^`]{10,200})`', content):
        payload = match.group(1)
        # Filter for likely payloads
        if any(c in payload for c in ["'", '"', '<', '>', '|', ';', '&&', '||', '$(']):
            payloads.append({'type': 'inline', 'content': payload})
    
    return payloads

def generate_sft_from_file(filepath: Path) -> list:
    """Generate SFT pairs from a PayloadsAllTheThings file"""
    sft_pairs = []
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
    except:
        return []
    
    if len(content) < 100:
        return []
    
    # Determine attack type from path
    rel_path = filepath.relative_to(RAW_DIR)
    folder_name = rel_path.parts[0] if rel_path.parts else ''
    
    attack_type = None
    for name, atype in ATTACK_TYPES.items():
        if name.lower() in folder_name.lower():
            attack_type = atype
            break
    
    if not attack_type:
        attack_type = folder_name.lower().replace(' ', '_').replace('-', '_')
    
    # Extract title
    title_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
    title = title_match.group(1) if title_match else filepath.stem.replace('-', ' ').title()
    
    # Clean content
    content_clean = re.sub(r'\n{3,}', '\n\n', content)
    
    # Main technique explanation (if README or main file)
    if 'readme' in filepath.stem.lower() or filepath.stem.lower() == folder_name.lower():
        output = content_clean[:2500]
        if len(content_clean) > 2500:
            output += "\n\n[... 상세 내용은 PayloadsAllTheThings 참조]"
        
        sft_pairs.append({
            'instruction': f"{title} 공격 기법에 대해 설명해줘.",
            'input': '',
            'output': output,
            'source': 'payloads_all_the_things',
            'attack_type': attack_type
        })
    
    # Extract payloads
    payloads = extract_payloads(content)
    
    if payloads:
        # Payload examples question
        payload_list = []
        for p in payloads[:10]:
            if p['type'] == 'code':
                payload_list.append(f"```{p['lang']}\n{p['content'][:500]}\n```")
            else:
                payload_list.append(f"`{p['content']}`")
        
        if payload_list:
            sft_pairs.append({
                'instruction': f"{title} 페이로드 예시를 보여줘.",
                'input': '',
                'output': f"## {title} Payloads\n\n" + "\n\n".join(payload_list[:5]),
                'source': 'payloads_all_the_things',
                'attack_type': attack_type
            })
    
    # Section-based extraction
    sections = re.findall(r'^##\s+(.+?)\n(.*?)(?=^##\s|\Z)', content, re.MULTILINE | re.DOTALL)
    for section_title, section_content in sections[:3]:
        section_content = section_content.strip()
        if len(section_content) > 200:
            sft_pairs.append({
                'instruction': f"{title}에서 {section_title.strip()}에 대해 설명해줘.",
                'input': '',
                'output': section_content[:2000],
                'source': 'payloads_all_the_things',
                'attack_type': attack_type
            })
    
    return sft_pairs

def main():
    print("=" * 60)
    print("PayloadsAllTheThings Collector")
    print("=" * 60)
    
    if not RAW_DIR.exists():
        print(f"[!] Raw data not found at {RAW_DIR}")
        return 1
    
    md_files = list(RAW_DIR.rglob("*.md"))
    print(f"\n[*] Found {len(md_files)} markdown files")
    
    all_sft = []
    
    for filepath in md_files:
        sft_pairs = generate_sft_from_file(filepath)
        all_sft.extend(sft_pairs)
    
    print(f"[*] Generated {len(all_sft)} SFT pairs")
    
    # Save
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    sft_path = SFT_DIR / "payloads_sft.jsonl"
    
    with open(sft_path, 'w', encoding='utf-8') as f:
        for pair in all_sft:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    
    print(f"[+] Saved to {sft_path}")
    
    # Attack type breakdown
    types = {}
    for pair in all_sft:
        t = pair.get('attack_type', 'unknown')
        types[t] = types.get(t, 0) + 1
    
    print("\n[*] Attack type breakdown:")
    for t, count in sorted(types.items(), key=lambda x: -x[1])[:15]:
        print(f"    {t}: {count}")
    
    return 0

if __name__ == '__main__':
    exit(main())
