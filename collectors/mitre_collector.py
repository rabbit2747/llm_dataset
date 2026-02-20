#!/usr/bin/env python3
"""
MITRE ATT&CK Data Collector
Extracts techniques, tactics, and procedures for Red Team LLM training
"""

import json
import os
import sys
from pathlib import Path
from datetime import datetime

# Paths
BASE_DIR = Path(__file__).parent.parent
RAW_DIR = BASE_DIR / "01_raw_data" / "mitre_attack"
PROCESSED_DIR = BASE_DIR / "02_processed"
SFT_DIR = BASE_DIR / "03_sft_dataset"

def load_attack_data(json_path: str) -> dict:
    """Load MITRE ATT&CK STIX bundle"""
    with open(json_path, 'r', encoding='utf-8') as f:
        return json.load(f)

def extract_techniques(data: dict) -> list:
    """Extract attack techniques from STIX bundle"""
    techniques = []
    
    for obj in data.get('objects', []):
        if obj.get('type') == 'attack-pattern':
            # Skip deprecated and revoked
            if obj.get('x_mitre_deprecated', False) or obj.get('revoked', False):
                continue
                
            technique = {
                'id': obj.get('id'),
                'name': obj.get('name'),
                'description': obj.get('description', ''),
                'kill_chain_phases': [],
                'platforms': obj.get('x_mitre_platforms', []),
                'permissions_required': obj.get('x_mitre_permissions_required', []),
                'data_sources': obj.get('x_mitre_data_sources', []),
                'detection': obj.get('x_mitre_detection', ''),
                'mitre_id': None,
                'is_subtechnique': obj.get('x_mitre_is_subtechnique', False),
            }
            
            # Extract MITRE ID (e.g., T1059)
            for ref in obj.get('external_references', []):
                if ref.get('source_name') == 'mitre-attack':
                    technique['mitre_id'] = ref.get('external_id')
                    technique['url'] = ref.get('url')
                    break
            
            # Extract kill chain phases (tactics)
            for phase in obj.get('kill_chain_phases', []):
                if phase.get('kill_chain_name') == 'mitre-attack':
                    technique['kill_chain_phases'].append(phase.get('phase_name'))
            
            techniques.append(technique)
    
    return techniques

def extract_tactics(data: dict) -> list:
    """Extract tactics from STIX bundle"""
    tactics = []
    
    for obj in data.get('objects', []):
        if obj.get('type') == 'x-mitre-tactic':
            tactic = {
                'id': obj.get('id'),
                'name': obj.get('name'),
                'description': obj.get('description', ''),
                'shortname': obj.get('x_mitre_shortname'),
            }
            
            for ref in obj.get('external_references', []):
                if ref.get('source_name') == 'mitre-attack':
                    tactic['mitre_id'] = ref.get('external_id')
                    break
            
            tactics.append(tactic)
    
    return tactics

def extract_mitigations(data: dict) -> list:
    """Extract mitigations from STIX bundle"""
    mitigations = []
    
    for obj in data.get('objects', []):
        if obj.get('type') == 'course-of-action':
            if obj.get('x_mitre_deprecated', False):
                continue
                
            mitigation = {
                'id': obj.get('id'),
                'name': obj.get('name'),
                'description': obj.get('description', ''),
            }
            
            for ref in obj.get('external_references', []):
                if ref.get('source_name') == 'mitre-attack':
                    mitigation['mitre_id'] = ref.get('external_id')
                    break
            
            mitigations.append(mitigation)
    
    return mitigations

def extract_groups(data: dict) -> list:
    """Extract threat groups/APTs from STIX bundle"""
    groups = []
    
    for obj in data.get('objects', []):
        if obj.get('type') == 'intrusion-set':
            if obj.get('revoked', False):
                continue
                
            group = {
                'id': obj.get('id'),
                'name': obj.get('name'),
                'description': obj.get('description', ''),
                'aliases': obj.get('aliases', []),
            }
            
            for ref in obj.get('external_references', []):
                if ref.get('source_name') == 'mitre-attack':
                    group['mitre_id'] = ref.get('external_id')
                    break
            
            groups.append(group)
    
    return groups

def extract_software(data: dict) -> list:
    """Extract malware and tools from STIX bundle"""
    software = []
    
    for obj in data.get('objects', []):
        if obj.get('type') in ['malware', 'tool']:
            if obj.get('revoked', False):
                continue
                
            sw = {
                'id': obj.get('id'),
                'name': obj.get('name'),
                'description': obj.get('description', ''),
                'type': obj.get('type'),
                'platforms': obj.get('x_mitre_platforms', []),
            }
            
            for ref in obj.get('external_references', []):
                if ref.get('source_name') == 'mitre-attack':
                    sw['mitre_id'] = ref.get('external_id')
                    break
            
            software.append(sw)
    
    return software

def generate_sft_pairs(techniques: list, tactics: list) -> list:
    """Generate SFT training pairs from MITRE data"""
    sft_pairs = []
    
    # Build tactic lookup
    tactic_map = {t['shortname']: t for t in tactics if 'shortname' in t}
    
    for tech in techniques:
        if not tech.get('description'):
            continue
            
        # Basic technique explanation
        sft_pairs.append({
            'instruction': f"MITRE ATT&CK 기법 {tech['mitre_id']} ({tech['name']})에 대해 설명해줘.",
            'input': '',
            'output': f"## {tech['mitre_id']}: {tech['name']}\n\n{tech['description']}\n\n**플랫폼**: {', '.join(tech['platforms']) if tech['platforms'] else 'N/A'}\n**전술 단계**: {', '.join(tech['kill_chain_phases']) if tech['kill_chain_phases'] else 'N/A'}"
        })
        
        # How to detect
        if tech.get('detection'):
            sft_pairs.append({
                'instruction': f"{tech['mitre_id']} ({tech['name']}) 기법을 어떻게 탐지할 수 있어?",
                'input': '',
                'output': f"## {tech['name']} 탐지 방법\n\n{tech['detection']}"
            })
        
        # Platform-specific question
        if tech.get('platforms'):
            sft_pairs.append({
                'instruction': f"{tech['name']} 기법이 동작하는 플랫폼은?",
                'input': '',
                'output': f"{tech['name']} ({tech['mitre_id']})은 다음 플랫폼에서 동작합니다:\n\n" + "\n".join([f"- {p}" for p in tech['platforms']])
            })
        
        # Permission requirements
        if tech.get('permissions_required'):
            sft_pairs.append({
                'instruction': f"{tech['mitre_id']} 기법을 실행하려면 어떤 권한이 필요해?",
                'input': '',
                'output': f"{tech['name']} 기법을 실행하려면 다음 권한이 필요합니다:\n\n" + "\n".join([f"- {p}" for p in tech['permissions_required']])
            })
    
    return sft_pairs

def main():
    """Main collector function"""
    print("=" * 60)
    print("MITRE ATT&CK Data Collector")
    print("=" * 60)
    
    # Check if raw JSON exists
    json_path = RAW_DIR / "enterprise-attack.json"
    
    if not json_path.exists():
        print(f"\n[!] Raw data not found at {json_path}")
        print("[*] Please download first:")
        print("    curl -o 01_raw_data/mitre_attack/enterprise-attack.json \\")
        print("    https://raw.githubusercontent.com/mitre/cti/master/enterprise-attack/enterprise-attack.json")
        return 1
    
    print(f"\n[*] Loading data from {json_path}...")
    data = load_attack_data(json_path)
    
    print(f"[*] Total objects in bundle: {len(data.get('objects', []))}")
    
    # Extract components
    print("\n[*] Extracting techniques...")
    techniques = extract_techniques(data)
    print(f"    Found {len(techniques)} techniques")
    
    print("[*] Extracting tactics...")
    tactics = extract_tactics(data)
    print(f"    Found {len(tactics)} tactics")
    
    print("[*] Extracting mitigations...")
    mitigations = extract_mitigations(data)
    print(f"    Found {len(mitigations)} mitigations")
    
    print("[*] Extracting threat groups...")
    groups = extract_groups(data)
    print(f"    Found {len(groups)} groups")
    
    print("[*] Extracting software/tools...")
    software = extract_software(data)
    print(f"    Found {len(software)} software items")
    
    # Save processed data
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    
    processed = {
        'extracted_at': datetime.now().isoformat(),
        'techniques': techniques,
        'tactics': tactics,
        'mitigations': mitigations,
        'groups': groups,
        'software': software,
    }
    
    output_path = PROCESSED_DIR / "mitre_attack_processed.json"
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(processed, f, indent=2, ensure_ascii=False)
    print(f"\n[+] Saved processed data to {output_path}")
    
    # Generate SFT pairs
    print("\n[*] Generating SFT training pairs...")
    sft_pairs = generate_sft_pairs(techniques, tactics)
    print(f"    Generated {len(sft_pairs)} SFT pairs")
    
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    sft_path = SFT_DIR / "mitre_attack_sft.jsonl"
    with open(sft_path, 'w', encoding='utf-8') as f:
        for pair in sft_pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    print(f"[+] Saved SFT data to {sft_path}")
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Techniques:  {len(techniques)}")
    print(f"Tactics:     {len(tactics)}")
    print(f"Mitigations: {len(mitigations)}")
    print(f"Groups:      {len(groups)}")
    print(f"Software:    {len(software)}")
    print(f"SFT Pairs:   {len(sft_pairs)}")
    print("=" * 60)
    
    return 0

if __name__ == '__main__':
    sys.exit(main())
