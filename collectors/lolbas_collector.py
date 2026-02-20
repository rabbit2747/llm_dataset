#!/usr/bin/env python3
"""
LOLBAS (Living Off The Land Binaries and Scripts) Collector
Extracts Windows binary exploitation techniques
"""

import json
import yaml
import re
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
RAW_DIR = BASE_DIR / "01_raw_data" / "lolbas" / "yml"
SFT_DIR = BASE_DIR / "03_sft_dataset"

# Category descriptions
CATEGORY_DESC = {
    'ADS': 'Alternate Data Streams',
    'AWL Bypass': '애플리케이션 화이트리스트 우회',
    'Compile': '코드 컴파일',
    'Copy': '파일 복사',
    'Credentials': '자격 증명 접근',
    'Decode': '데이터 디코딩',
    'Download': '파일 다운로드',
    'Dump': '메모리/데이터 덤프',
    'Encode': '데이터 인코딩',
    'Execute': '코드 실행',
    'Reconnaissance': '정찰/정보 수집',
    'UAC Bypass': 'UAC 우회',
    'Upload': '파일 업로드',
}

def parse_lolbas_yaml(filepath: Path) -> dict:
    """Parse a LOLBAS YAML file"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        return yaml.safe_load(content)
    except:
        return None

def generate_sft_from_binary(data: dict) -> list:
    """Generate SFT pairs from a LOLBAS entry"""
    sft_pairs = []
    
    if not data:
        return []
    
    name = data.get('Name', '')
    description = data.get('Description', '')
    commands = data.get('Commands', [])
    full_path = data.get('Full_Path', [])
    
    if not name or not commands:
        return []
    
    # Overview
    categories = list(set(cmd.get('Category', '') for cmd in commands if cmd.get('Category')))
    cat_descs = [CATEGORY_DESC.get(c, c) for c in categories]
    
    overview = f"## {name}\n\n"
    if description:
        overview += f"{description}\n\n"
    if full_path:
        paths = full_path if isinstance(full_path, list) else [full_path]
        overview += f"**경로**: {', '.join(str(p) for p in paths[:3])}\n\n"
    if categories:
        overview += f"**기능**: {', '.join(cat_descs)}"
    
    sft_pairs.append({
        'instruction': f"LOLBAS: {name}로 무엇을 할 수 있어?",
        'input': '',
        'output': overview,
        'source': 'lolbas',
        'binary': name
    })
    
    # Individual commands
    for cmd in commands[:5]:  # Max 5 per binary
        command = cmd.get('Command', '')
        category = cmd.get('Category', '')
        desc = cmd.get('Description', '')
        usecase = cmd.get('Usecase', '')
        
        if command:
            output = f"## {name} - {CATEGORY_DESC.get(category, category)}\n\n"
            if desc:
                output += f"{desc}\n\n"
            if usecase:
                output += f"**Use Case**: {usecase}\n\n"
            output += f"```cmd\n{command}\n```"
            
            sft_pairs.append({
                'instruction': f"Windows에서 {name}을 사용해 {CATEGORY_DESC.get(category, category)}하는 방법은?",
                'input': '',
                'output': output,
                'source': 'lolbas',
                'binary': name,
                'category': category
            })
    
    # Detection
    detection = data.get('Detection', [])
    if detection:
        det_list = []
        for det in detection:
            if isinstance(det, dict):
                det_type = det.get('IOC', det.get('Type', ''))
                if det_type:
                    det_list.append(f"- {det_type}")
        
        if det_list:
            sft_pairs.append({
                'instruction': f"{name} 악용을 탐지하는 방법은?",
                'input': '',
                'output': f"## {name} 탐지 방법\n\n" + "\n".join(det_list[:10]),
                'source': 'lolbas',
                'binary': name
            })
    
    return sft_pairs

def main():
    print("=" * 60)
    print("LOLBAS Collector")
    print("=" * 60)
    
    # LOLBAS has multiple directories
    base_lolbas = BASE_DIR / "01_raw_data" / "lolbas"
    
    if not base_lolbas.exists():
        print(f"[!] Raw data not found at {base_lolbas}")
        return 1
    
    # Find all YAML files
    yaml_files = []
    for subdir in ['yml/OSBinaries', 'yml/OSLibraries', 'yml/OSScripts', 'yml/OtherMSBinaries']:
        path = base_lolbas / subdir
        if path.exists():
            yaml_files.extend(path.glob("*.yml"))
    
    print(f"\n[*] Found {len(yaml_files)} YAML files")
    
    all_sft = []
    binaries_processed = 0
    
    for filepath in yaml_files:
        data = parse_lolbas_yaml(filepath)
        if data:
            sft_pairs = generate_sft_from_binary(data)
            all_sft.extend(sft_pairs)
            binaries_processed += 1
    
    print(f"[*] Processed {binaries_processed} binaries")
    print(f"[*] Generated {len(all_sft)} SFT pairs")
    
    # Save
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    sft_path = SFT_DIR / "lolbas_sft.jsonl"
    
    with open(sft_path, 'w', encoding='utf-8') as f:
        for pair in all_sft:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    
    print(f"[+] Saved to {sft_path}")
    
    # Category breakdown
    cats = {}
    for pair in all_sft:
        c = pair.get('category', 'overview')
        cats[c] = cats.get(c, 0) + 1
    
    print("\n[*] Category breakdown:")
    for c, count in sorted(cats.items(), key=lambda x: -x[1]):
        print(f"    {c}: {count}")
    
    return 0

if __name__ == '__main__':
    exit(main())
