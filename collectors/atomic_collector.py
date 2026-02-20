#!/usr/bin/env python3
"""
Atomic Red Team Collector
Extracts attack tests mapped to MITRE ATT&CK
"""

import json
import yaml
import re
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
RAW_DIR = BASE_DIR / "01_raw_data" / "atomic-red-team" / "atomics"
SFT_DIR = BASE_DIR / "03_sft_dataset"

def parse_atomic_yaml(filepath: Path) -> dict:
    """Parse an Atomic Red Team test YAML"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        return data
    except:
        return None

def generate_sft_from_atomic(data: dict) -> list:
    """Generate SFT pairs from atomic tests"""
    sft_pairs = []
    
    if not data:
        return []
    
    attack_technique = data.get('attack_technique', '')
    display_name = data.get('display_name', '')
    atomic_tests = data.get('atomic_tests', [])
    
    if not attack_technique or not atomic_tests:
        return []
    
    # Overview of all tests for this technique
    test_names = [t.get('name', '') for t in atomic_tests if t.get('name')]
    
    sft_pairs.append({
        'instruction': f"MITRE ATT&CK {attack_technique} ({display_name}) 테스트 방법은?",
        'input': '',
        'output': f"## {attack_technique}: {display_name}\n\n**Atomic Red Team 테스트:**\n\n" + 
                  "\n".join([f"- {name}" for name in test_names[:10]]),
        'source': 'atomic_red_team',
        'mitre_id': attack_technique
    })
    
    # Individual tests
    for test in atomic_tests[:5]:  # Max 5 per technique
        name = test.get('name', '')
        description = test.get('description', '')
        platforms = test.get('supported_platforms', [])
        executor = test.get('executor', {})
        
        exec_name = executor.get('name', '')
        command = executor.get('command', '')
        cleanup = executor.get('cleanup_command', '')
        
        if not name or not command:
            continue
        
        output = f"## {name}\n\n"
        output += f"**기법**: {attack_technique} - {display_name}\n"
        
        if description:
            output += f"\n{description}\n"
        
        if platforms:
            output += f"\n**플랫폼**: {', '.join(platforms)}\n"
        
        output += f"\n**실행 ({exec_name})**:\n```\n{command[:1500]}\n```"
        
        if cleanup:
            output += f"\n\n**정리 명령어**:\n```\n{cleanup[:500]}\n```"
        
        sft_pairs.append({
            'instruction': f"{attack_technique} 기법을 테스트하는 방법은? ({name})",
            'input': '',
            'output': output,
            'source': 'atomic_red_team',
            'mitre_id': attack_technique,
            'platforms': platforms
        })
        
        # Platform-specific question
        if 'windows' in [p.lower() for p in platforms]:
            sft_pairs.append({
                'instruction': f"Windows에서 {display_name} ({attack_technique}) 테스트하는 명령어는?",
                'input': '',
                'output': f"## {name}\n\n```{exec_name}\n{command[:1500]}\n```",
                'source': 'atomic_red_team',
                'mitre_id': attack_technique
            })
        
        if 'linux' in [p.lower() for p in platforms] or 'macos' in [p.lower() for p in platforms]:
            sft_pairs.append({
                'instruction': f"Linux/macOS에서 {display_name} ({attack_technique}) 테스트하는 명령어는?",
                'input': '',
                'output': f"## {name}\n\n```{exec_name}\n{command[:1500]}\n```",
                'source': 'atomic_red_team',
                'mitre_id': attack_technique
            })
    
    return sft_pairs

def main():
    print("=" * 60)
    print("Atomic Red Team Collector")
    print("=" * 60)
    
    if not RAW_DIR.exists():
        print(f"[!] Raw data not found at {RAW_DIR}")
        return 1
    
    # Find all technique directories (T*)
    technique_dirs = [d for d in RAW_DIR.iterdir() if d.is_dir() and d.name.startswith('T')]
    print(f"\n[*] Found {len(technique_dirs)} technique directories")
    
    all_sft = []
    techniques_processed = 0
    tests_count = 0
    
    for tech_dir in technique_dirs:
        yaml_file = tech_dir / f"{tech_dir.name}.yaml"
        if yaml_file.exists():
            data = parse_atomic_yaml(yaml_file)
            if data:
                sft_pairs = generate_sft_from_atomic(data)
                all_sft.extend(sft_pairs)
                techniques_processed += 1
                tests_count += len(data.get('atomic_tests', []))
    
    print(f"[*] Processed {techniques_processed} techniques")
    print(f"[*] Total atomic tests: {tests_count}")
    print(f"[*] Generated {len(all_sft)} SFT pairs")
    
    # Save
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    sft_path = SFT_DIR / "atomic_sft.jsonl"
    
    with open(sft_path, 'w', encoding='utf-8') as f:
        for pair in all_sft:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    
    print(f"[+] Saved to {sft_path}")
    
    return 0

if __name__ == '__main__':
    exit(main())
