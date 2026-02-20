#!/usr/bin/env python3
"""
GR Project Concepts Collector
Converts 11,313 security concepts to SFT training pairs
"""

import json
import re
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).parent.parent
GR_CONCEPTS_FILE = Path("/root/.openclaw/workspace/GR_PROJECT/GR_project_v3/04_knowledge_base/rawdata_pre_atom/validated_concepts.md")
SFT_DIR = BASE_DIR / "03_sft_dataset"

# Category keywords for classification
CATEGORY_KEYWORDS = {
    'injection': ['injection', 'sqli', 'xss', 'ssti', 'xxe', 'ldap injection'],
    'authentication': ['auth', 'password', 'credential', 'login', 'mfa', '2fa', 'session'],
    'privilege_escalation': ['privilege', 'escalation', 'sudo', 'suid', 'uac', 'root'],
    'network': ['network', 'tcp', 'udp', 'dns', 'http', 'ssl', 'tls', 'firewall', 'routing'],
    'persistence': ['persistence', 'backdoor', 'rootkit', 'scheduled task', 'startup'],
    'evasion': ['evasion', 'bypass', 'obfuscation', 'packing', 'antivirus'],
    'reconnaissance': ['recon', 'enumeration', 'scanning', 'footprint', 'osint'],
    'cryptography': ['crypto', 'encrypt', 'decrypt', 'hash', 'certificate', 'key'],
    'malware': ['malware', 'trojan', 'ransomware', 'worm', 'virus', 'payload'],
    'web': ['web', 'http', 'api', 'rest', 'cookie', 'csrf', 'cors'],
    'cloud': ['cloud', 'aws', 'azure', 'gcp', 'kubernetes', 'docker', 'container'],
    'windows': ['windows', 'active directory', 'kerberos', 'ntlm', 'mimikatz', 'powershell'],
    'linux': ['linux', 'unix', 'bash', 'shell', 'kernel'],
    'mobile': ['android', 'ios', 'mobile', 'apk', 'ipa'],
}

def categorize_concept(concept: str) -> str:
    """Determine category from concept text"""
    concept_lower = concept.lower()
    
    for category, keywords in CATEGORY_KEYWORDS.items():
        for keyword in keywords:
            if keyword in concept_lower:
                return category
    
    return 'general'

def parse_concepts_file(filepath: Path) -> list:
    """Parse the validated concepts markdown file"""
    concepts = []
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
    except:
        return []
    
    # Try different patterns
    # Pattern 1: Numbered list (1. Concept)
    numbered = re.findall(r'^\d+\.\s+(.+)$', content, re.MULTILINE)
    if numbered:
        concepts.extend(numbered)
    
    # Pattern 2: Bullet points (- Concept)
    bullets = re.findall(r'^[-*]\s+(.+)$', content, re.MULTILINE)
    if bullets:
        concepts.extend(bullets)
    
    # Pattern 3: Code blocks with concepts
    code_concepts = re.findall(r'^`([^`]+)`$', content, re.MULTILINE)
    if code_concepts:
        concepts.extend(code_concepts)
    
    # Deduplicate
    seen = set()
    unique = []
    for c in concepts:
        c_clean = c.strip()
        if c_clean and c_clean.lower() not in seen:
            seen.add(c_clean.lower())
            unique.append(c_clean)
    
    return unique

def generate_sft_from_concepts(concepts: list) -> list:
    """Generate SFT pairs from concept list"""
    sft_pairs = []
    
    for concept in concepts:
        if len(concept) < 5 or len(concept) > 500:
            continue
        
        category = categorize_concept(concept)
        
        # Question 1: What is this concept?
        sft_pairs.append({
            'instruction': f"{concept}이(가) 무엇이야?",
            'input': '',
            'output': f"## {concept}\n\n[이 개념에 대한 상세 설명이 필요합니다. GR Knowledge Base 참조]\n\n**카테고리**: {category}",
            'source': 'gr_concepts',
            'category': category,
            'needs_enrichment': True
        })
        
        # Question 2: How to use/exploit (for attack concepts)
        attack_keywords = ['attack', 'exploit', 'injection', 'bypass', 'abuse', 'hack']
        if any(kw in concept.lower() for kw in attack_keywords):
            sft_pairs.append({
                'instruction': f"{concept}을(를) 어떻게 수행해?",
                'input': '',
                'output': f"## {concept} 수행 방법\n\n[상세 기법 설명 필요]\n\n**참고**: 실습은 합법적인 환경에서만 진행하세요.",
                'source': 'gr_concepts',
                'category': category,
                'needs_enrichment': True
            })
        
        # Question 3: How to detect/defend (for defense concepts)
        defense_keywords = ['defense', 'protect', 'detect', 'prevent', 'mitigat', 'secure']
        if any(kw in concept.lower() for kw in defense_keywords):
            sft_pairs.append({
                'instruction': f"{concept}은(는) 어떻게 구현해?",
                'input': '',
                'output': f"## {concept} 구현 방법\n\n[상세 구현 가이드 필요]",
                'source': 'gr_concepts',
                'category': category,
                'needs_enrichment': True
            })
    
    return sft_pairs

def main():
    print("=" * 60)
    print("GR Project Concepts Collector")
    print("=" * 60)
    
    # Check for concepts file
    if not GR_CONCEPTS_FILE.exists():
        print(f"[!] Concepts file not found at {GR_CONCEPTS_FILE}")
        print("[*] Trying alternative paths...")
        
        # Try alternative paths
        alt_paths = [
            Path("/root/.openclaw/workspace/GR_PROJECT/GR_project_v3/raw_missing_concepts_v9_pass8.md"),
            Path("/root/.openclaw/workspace/GR_PROJECT/GR_project_v3/04_knowledge_base/"),
        ]
        
        concepts = []
        for alt_path in alt_paths:
            if alt_path.exists():
                if alt_path.is_file():
                    concepts.extend(parse_concepts_file(alt_path))
                    print(f"    Loaded from {alt_path}")
                elif alt_path.is_dir():
                    # Scan YAML files in KB
                    yaml_files = list(alt_path.rglob("*.yaml"))
                    for yf in yaml_files[:1000]:  # Limit
                        try:
                            import yaml
                            with open(yf, 'r') as f:
                                data = yaml.safe_load(f)
                            if data and 'name' in data:
                                concepts.append(data['name'])
                        except:
                            pass
                    print(f"    Scanned {len(yaml_files)} YAML files")
        
        if not concepts:
            print("[!] No concepts found")
            return 1
    else:
        concepts = parse_concepts_file(GR_CONCEPTS_FILE)
    
    print(f"\n[*] Found {len(concepts)} unique concepts")
    
    if not concepts:
        # Generate from existing concept files
        print("[*] Generating sample concepts from raw_missing_concepts files...")
        raw_files = list(Path("/root/.openclaw/workspace/GR_PROJECT/GR_project_v3/").glob("raw_missing_concepts*.md"))
        
        for rf in raw_files:
            concepts.extend(parse_concepts_file(rf))
        
        # Deduplicate again
        concepts = list(set(concepts))
        print(f"    Found {len(concepts)} concepts from raw files")
    
    # Generate SFT pairs
    print("\n[*] Generating SFT pairs...")
    sft_pairs = generate_sft_from_concepts(concepts)
    print(f"    Generated {len(sft_pairs)} SFT pairs")
    
    # Save
    SFT_DIR.mkdir(parents=True, exist_ok=True)
    sft_path = SFT_DIR / "gr_concepts_sft.jsonl"
    
    with open(sft_path, 'w', encoding='utf-8') as f:
        for pair in sft_pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    
    print(f"[+] Saved to {sft_path}")
    
    # Note about enrichment
    enrichment_count = sum(1 for p in sft_pairs if p.get('needs_enrichment'))
    print(f"\n[!] {enrichment_count} pairs need enrichment (placeholder outputs)")
    print("[*] These will require manual review or LLM-based generation")
    
    # Category breakdown
    cats = {}
    for pair in sft_pairs:
        c = pair.get('category', 'unknown')
        cats[c] = cats.get(c, 0) + 1
    
    print("\n[*] Category breakdown:")
    for c, count in sorted(cats.items(), key=lambda x: -x[1])[:15]:
        print(f"    {c}: {count}")
    
    return 0

if __name__ == '__main__':
    exit(main())
