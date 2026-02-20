#!/usr/bin/env python3
"""
GTFOBins Collector - Updated for new YAML structure
"""

import json
import yaml
import re
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
RAW_DIR = BASE_DIR / "01_raw_data" / "gtfobins"
BINS_DIR = RAW_DIR / "_gtfobins"
SFT_DIR = BASE_DIR / "03_sft_dataset"

FUNCTION_DESC = {
    'shell': '셸 획득',
    'command': '임의 명령어 실행',
    'reverse-shell': '리버스 셸',
    'bind-shell': '바인드 셸',
    'file-upload': '파일 업로드',
    'file-download': '파일 다운로드',
    'file-write': '파일 쓰기',
    'file-read': '파일 읽기',
    'library-load': '라이브러리 로드',
    'suid': 'SUID 권한 상승',
    'sudo': 'sudo 권한 상승',
    'capabilities': 'Linux capabilities 악용',
    'upload': '파일 업로드',
    'download': '파일 다운로드',
}

def parse_gtfobin(filepath: Path) -> dict:
    """Parse a GTFOBins YAML file"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Handle YAML with document markers
        content = re.sub(r'^---\n', '', content)
        content = re.sub(r'\n\.\.\.$', '', content)
        
        data = yaml.safe_load(content)
        if data:
            data['name'] = filepath.name
        return data
    except Exception as e:
        return None

def generate_sft_from_binary(data: dict) -> list:
    """Generate SFT pairs from a GTFOBins entry"""
    sft_pairs = []
    
    if not data:
        return []
    
    binary = data.get('name', 'unknown')
    functions = data.get('functions', {})
    
    if not functions:
        return []
    
    # List all functions
    func_list = list(functions.keys())
    
    sft_pairs.append({
        'instruction': f"GTFOBins: {binary} 바이너리로 무엇을 할 수 있어?",
        'input': '',
        'output': f"## {binary}\n\n**{binary}** 바이너리는 다음 기능에 악용될 수 있습니다:\n\n" + 
                  "\n".join([f"- **{f}**: {FUNCTION_DESC.get(f, f)}" for f in func_list]),
        'source': 'gtfobins',
        'binary': binary
    })
    
    # Individual techniques
    for func_name, techniques in functions.items():
        if not isinstance(techniques, list):
            continue
        
        for tech in techniques[:2]:  # Max 2 per function
            if not isinstance(tech, dict):
                continue
            
            code = tech.get('code', '')
            comment = tech.get('comment', '')
            contexts = tech.get('contexts', {})
            
            if code:
                output = f"## {binary} - {FUNCTION_DESC.get(func_name, func_name)}\n\n"
                if comment:
                    output += f"{comment}\n\n"
                output += f"**기본 명령어**:\n```bash\n{code}\n```\n"
                
                # Add SUID/sudo variants if different
                if contexts:
                    if contexts.get('suid') and isinstance(contexts['suid'], dict):
                        suid_code = contexts['suid'].get('code', '')
                        if suid_code and suid_code != code:
                            output += f"\n**SUID 버전**:\n```bash\n{suid_code}\n```"
                
                sft_pairs.append({
                    'instruction': f"{binary}를 사용해서 {FUNCTION_DESC.get(func_name, func_name)}하는 방법은?",
                    'input': '',
                    'output': output,
                    'source': 'gtfobins',
                    'binary': binary,
                    'function': func_name
                })
    
    return sft_pairs

def main():
    print("=" * 60)
    print("GTFOBins Collector")
    print("=" * 60)
    
    if not BINS_DIR.exists():
        print(f"[!] Raw data not found at {BINS_DIR}")
        return 1
    
    # Find all binary files (no extension)
    bin_files = [f for f in BINS_DIR.iterdir() if f.is_file() and '.' not in f.name]
    print(f"\n[*] Found {len(bin_files)} binary files")
    
    all_sft = []
    binaries_processed = 0
    
    for filepath in bin_files:
        data = parse_gtfobin(filepath)
        if data and data.get('functions'):
            sft_pairs = generate_sft_from_binary(data)
            all_sft.extend(sft_pairs)
            binaries_processed += 1
    
    print(f"[*] Processed {binaries_processed} binaries")
    print(f"[*] Generated {len(all_sft)} SFT pairs")
    
    # Save
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    sft_path = SFT_DIR / "gtfobins_sft.jsonl"
    
    with open(sft_path, 'w', encoding='utf-8') as f:
        for pair in all_sft:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    
    print(f"[+] Saved to {sft_path}")
    
    # Function breakdown
    funcs = {}
    for pair in all_sft:
        f = pair.get('function', 'overview')
        funcs[f] = funcs.get(f, 0) + 1
    
    print("\n[*] Function breakdown:")
    for f, count in sorted(funcs.items(), key=lambda x: -x[1]):
        print(f"    {f}: {count}")
    
    return 0

if __name__ == '__main__':
    exit(main())
