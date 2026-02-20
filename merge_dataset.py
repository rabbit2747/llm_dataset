#!/usr/bin/env python3
"""
Merge all SFT datasets and create training-ready files
"""

import json
import random
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(__file__).parent
SFT_DIR = BASE_DIR / "03_sft_dataset"
OUTPUT_DIR = BASE_DIR / "04_final_dataset"

def load_jsonl(filepath: Path) -> list:
    """Load JSONL file"""
    data = []
    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                data.append(json.loads(line.strip()))
            except:
                pass
    return data

def validate_pair(pair: dict) -> bool:
    """Validate a single SFT pair"""
    instruction = pair.get('instruction', '')
    output = pair.get('output', '')
    
    # Minimum lengths
    if len(instruction) < 5 or len(output) < 20:
        return False
    
    # No placeholder outputs
    if '[설명 없음]' in output or '[정보 필요]' in output:
        return False
    
    return True

def clean_pair(pair: dict) -> dict:
    """Clean and normalize a pair"""
    return {
        'instruction': pair.get('instruction', '').strip(),
        'input': pair.get('input', '').strip(),
        'output': pair.get('output', '').strip(),
    }

def main():
    print("=" * 60)
    print("SFT Dataset Merger")
    print("=" * 60)
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Load all JSONL files
    all_data = []
    source_stats = {}
    
    for jsonl_file in SFT_DIR.glob("*.jsonl"):
        data = load_jsonl(jsonl_file)
        source_name = jsonl_file.stem
        source_stats[source_name] = len(data)
        
        # Add source tag
        for item in data:
            item['_source'] = source_name
        
        all_data.extend(data)
        print(f"[*] Loaded {len(data):,} from {jsonl_file.name}")
    
    print(f"\n[*] Total loaded: {len(all_data):,} pairs")
    
    # Validate and clean
    valid_data = []
    invalid_count = 0
    
    for pair in all_data:
        if validate_pair(pair):
            valid_data.append(clean_pair(pair))
        else:
            invalid_count += 1
    
    print(f"[*] Valid pairs: {len(valid_data):,}")
    print(f"[*] Invalid/filtered: {invalid_count:,}")
    
    # Deduplicate by instruction
    seen_instructions = set()
    unique_data = []
    
    for pair in valid_data:
        inst = pair['instruction'].lower()
        if inst not in seen_instructions:
            seen_instructions.add(inst)
            unique_data.append(pair)
    
    print(f"[*] After deduplication: {len(unique_data):,}")
    
    # Shuffle
    random.seed(42)
    random.shuffle(unique_data)
    
    # Split: 90% train, 10% eval
    split_idx = int(len(unique_data) * 0.9)
    train_data = unique_data[:split_idx]
    eval_data = unique_data[split_idx:]
    
    print(f"\n[*] Train set: {len(train_data):,}")
    print(f"[*] Eval set: {len(eval_data):,}")
    
    # Save outputs
    timestamp = datetime.now().strftime("%Y%m%d")
    
    # Full dataset
    full_path = OUTPUT_DIR / f"redteam_sft_full_{timestamp}.jsonl"
    with open(full_path, 'w', encoding='utf-8') as f:
        for pair in unique_data:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    print(f"\n[+] Saved full dataset: {full_path}")
    
    # Train split
    train_path = OUTPUT_DIR / f"redteam_sft_train_{timestamp}.jsonl"
    with open(train_path, 'w', encoding='utf-8') as f:
        for pair in train_data:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    print(f"[+] Saved train set: {train_path}")
    
    # Eval split
    eval_path = OUTPUT_DIR / f"redteam_sft_eval_{timestamp}.jsonl"
    with open(eval_path, 'w', encoding='utf-8') as f:
        for pair in eval_data:
            f.write(json.dumps(pair, ensure_ascii=False) + '\n')
    print(f"[+] Saved eval set: {eval_path}")
    
    # Alpaca format (for compatibility)
    alpaca_data = []
    for pair in unique_data:
        alpaca_data.append({
            'instruction': pair['instruction'],
            'input': pair['input'],
            'output': pair['output']
        })
    
    alpaca_path = OUTPUT_DIR / f"redteam_alpaca_{timestamp}.json"
    with open(alpaca_path, 'w', encoding='utf-8') as f:
        json.dump(alpaca_data, f, indent=2, ensure_ascii=False)
    print(f"[+] Saved Alpaca format: {alpaca_path}")
    
    # Stats file
    stats = {
        'created': datetime.now().isoformat(),
        'total_pairs': len(unique_data),
        'train_pairs': len(train_data),
        'eval_pairs': len(eval_data),
        'sources': source_stats,
        'filtered': invalid_count,
        'duplicates_removed': len(valid_data) - len(unique_data),
    }
    
    stats_path = OUTPUT_DIR / "dataset_stats.json"
    with open(stats_path, 'w', encoding='utf-8') as f:
        json.dump(stats, f, indent=2)
    print(f"[+] Saved stats: {stats_path}")
    
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Total unique pairs: {len(unique_data):,}")
    print(f"Train / Eval split: {len(train_data):,} / {len(eval_data):,}")
    print(f"Files saved to: {OUTPUT_DIR}")
    print("=" * 60)
    
    return 0

if __name__ == '__main__':
    exit(main())
