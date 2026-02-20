#!/usr/bin/env python3
"""
GR Knowledge Base Collector v2
Extracts SFT training data from GR atom YAML files (correct structure)
"""

import json
import yaml
import re
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent
KB_DIR = Path("/root/.openclaw/workspace/GR_PROJECT/GR_project_v3/04_knowledge_base/atom_data")
SFT_DIR = BASE_DIR / "03_sft_dataset"

TYPE_QUESTIONS = {
    'technique': [
        ("이(가) 무엇이야?", "what"),
        ("은(는) 왜 중요해?", "why"),
        ("을(를) 어떻게 수행해?", "how"),
    ],
    'concept': [
        ("이(가) 무엇이야?", "what"),
        ("이(가) 왜 중요해?", "why"),
    ],
    'vulnerability': [
        ("취약점이 무엇이야?", "what"),
        ("취약점은 왜 위험해?", "why"),
        ("취약점을 어떻게 악용해?", "how"),
    ],
    'control': [
        ("이(가) 무엇이야?", "what"),
        ("이(가) 왜 필요해?", "why"),
        ("을(를) 어떻게 구현해?", "how"),
    ],
    'tool': [
        ("이(가) 무엇이야?", "what"),
        ("을(를) 어떻게 사용해?", "how"),
    ],
    'component': [
        ("이(가) 무엇이야?", "what"),
    ],
}

def parse_yaml_atom(filepath: Path) -> dict:
    """Parse a GR atom YAML file with new structure"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)
        
        if not data:
            return None
        
        # Extract key fields from nested structure
        identity = data.get('identity', {})
        classification = data.get('classification', {})
        definition = data.get('definition', {})
        properties = data.get('properties', {})
        relations = data.get('relations', {})
        
        parsed = {
            'id': identity.get('id', ''),
            'name': identity.get('name', ''),
            'aliases': identity.get('aliases', []),
            'type': classification.get('type', 'concept'),
            'is_infrastructure': classification.get('is_infrastructure', False),
            'layer': classification.get('gr_coordinates', {}).get('layer', ''),
            'zone': classification.get('gr_coordinates', {}).get('zone', ''),
            'atom_tags': classification.get('gr_coordinates', {}).get('atom_tags', []),
            'what': definition.get('what', ''),
            'why': definition.get('why', ''),
            'how': definition.get('how', ''),
            'properties': properties,
            'relations': relations,
            '_filepath': str(filepath)
        }
        
        return parsed
    except Exception as e:
        return None

def generate_sft_from_atom(data: dict) -> list:
    """Generate SFT pairs from a parsed atom"""
    sft_pairs = []
    
    if not data or not data.get('name'):
        return []
    
    name = data['name']
    atom_id = data.get('id', '')
    atom_type = data.get('type', 'concept')
    aliases = data.get('aliases', [])
    
    what = data.get('what', '').strip()
    why = data.get('why', '').strip()
    how = data.get('how', '').strip()
    
    # Build metadata
    meta_parts = []
    if atom_id:
        meta_parts.append(f"**ID**: {atom_id}")
    if data.get('layer'):
        meta_parts.append(f"**Layer**: {data['layer']}")
    if data.get('zone'):
        meta_parts.append(f"**Zone**: {data['zone']}")
    if data.get('atom_tags'):
        tags = data['atom_tags']
        if isinstance(tags, list):
            meta_parts.append(f"**Tags**: {', '.join(tags)}")
    
    meta_str = " | ".join(meta_parts) if meta_parts else ""
    
    # Questions based on available content
    questions = TYPE_QUESTIONS.get(atom_type, TYPE_QUESTIONS['concept'])
    
    for suffix, field in questions:
        content = data.get(field, '')
        if not content:
            continue
        
        output = f"## {name}\n\n{content}"
        if meta_str:
            output += f"\n\n---\n{meta_str}"
        
        sft_pairs.append({
            'instruction': f"{name}{suffix}",
            'input': '',
            'output': output.strip(),
            'source': 'gr_kb',
            'atom_id': atom_id,
            'type': atom_type
        })
    
    # Alias-based questions
    if aliases and what:
        for alias in aliases[:2]:  # Max 2 aliases
            if alias != name and len(alias) > 3:
                sft_pairs.append({
                    'instruction': f"{alias}이(가) 무엇이야?",
                    'input': '',
                    'output': f"**{alias}**은(는) **{name}**과 같은 개념입니다.\n\n{what}",
                    'source': 'gr_kb',
                    'atom_id': atom_id,
                    'type': atom_type
                })
    
    # Combined What-Why-How
    if what and why and how:
        full_output = f"## {name}\n\n"
        full_output += f"### 정의\n{what}\n\n"
        full_output += f"### 중요성\n{why}\n\n"
        full_output += f"### 방법\n{how}"
        if meta_str:
            full_output += f"\n\n---\n{meta_str}"
        
        sft_pairs.append({
            'instruction': f"{name}에 대해 상세히 설명해줘.",
            'input': '',
            'output': full_output.strip(),
            'source': 'gr_kb',
            'atom_id': atom_id,
            'type': atom_type
        })
    
    return sft_pairs

def main():
    print("=" * 60)
    print("GR Knowledge Base Collector v2")
    print("=" * 60)
    
    if not KB_DIR.exists():
        print(f"[!] KB directory not found at {KB_DIR}")
        return 1
    
    # Find all YAML files in atom_data subdirectories
    yaml_files = list(KB_DIR.rglob("*.yaml"))
    # Exclude registry files
    yaml_files = [f for f in yaml_files if 'registry' not in f.name.lower()]
    
    print(f"\n[*] Found {len(yaml_files)} YAML atom files")
    
    all_sft = []
    atoms_processed = 0
    atoms_with_content = 0
    type_counts = {}
    
    for filepath in yaml_files:
        data = parse_yaml_atom(filepath)
        if data and data.get('name'):
            sft_pairs = generate_sft_from_atom(data)
            if sft_pairs:
                all_sft.extend(sft_pairs)
                atoms_processed += 1
                
                if data.get('what') or data.get('how'):
                    atoms_with_content += 1
                
                atom_type = data.get('type', 'unknown')
                type_counts[atom_type] = type_counts.get(atom_type, 0) + 1
    
    print(f"[*] Processed {atoms_processed} atoms")
    print(f"[*] Atoms with content (what/how): {atoms_with_content}")
    print(f"[*] Generated {len(all_sft)} SFT pairs")
    
    # Save
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    sft_path = SFT_DIR / "gr_kb_sft.jsonl"
    
    with open(sft_path, 'w', encoding='utf-8') as f:
        for pair in all_sft:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    
    print(f"[+] Saved to {sft_path}")
    
    # Type breakdown
    print("\n[*] Atom type breakdown:")
    for t, count in sorted(type_counts.items(), key=lambda x: -x[1]):
        print(f"    {t}: {count}")
    
    return 0

if __name__ == '__main__':
    exit(main())
