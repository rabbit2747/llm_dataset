#!/usr/bin/env python3
"""
Red Team LLM QLoRA Training Script
RTX 4070 Ti 12GB 최적화
"""

import torch
from datasets import load_dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    TrainingArguments,
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from trl import SFTTrainer
import os

# ============== 설정 ==============
MODEL_NAME = "meta-llama/Meta-Llama-3.1-8B-Instruct"
# MODEL_NAME = "mistralai/Mistral-7B-Instruct-v0.3"

TRAIN_DATA = "04_final_dataset/redteam_sft_train_20260220.jsonl"
EVAL_DATA = "04_final_dataset/redteam_sft_eval_20260220.jsonl"
OUTPUT_DIR = "output/redteam-llm-v1"

os.makedirs(OUTPUT_DIR, exist_ok=True)

# ============== 4-bit 양자화 설정 ==============
bnb_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.bfloat16,
    bnb_4bit_use_double_quant=True,
)

# ============== 모델 로드 ==============
print("=" * 50)
print("Loading model...")
print("=" * 50)

model = AutoModelForCausalLM.from_pretrained(
    MODEL_NAME,
    quantization_config=bnb_config,
    device_map="auto",
    trust_remote_code=True,
    # attn_implementation="flash_attention_2",  # Flash Attention 설치 시 활성화
)

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
tokenizer.pad_token = tokenizer.eos_token
tokenizer.padding_side = "right"

# ============== LoRA 설정 ==============
lora_config = LoraConfig(
    r=64,
    lora_alpha=128,
    target_modules=[
        "q_proj", "k_proj", "v_proj", "o_proj",
        "gate_proj", "up_proj", "down_proj",
    ],
    lora_dropout=0.05,
    bias="none",
    task_type="CAUSAL_LM",
)

model = prepare_model_for_kbit_training(model)
model = get_peft_model(model, lora_config)

print("\n" + "=" * 50)
print("Trainable Parameters:")
model.print_trainable_parameters()
print("=" * 50)

# ============== 데이터셋 로드 ==============
print("\nLoading dataset...")
train_dataset = load_dataset("json", data_files=TRAIN_DATA, split="train")
eval_dataset = load_dataset("json", data_files=EVAL_DATA, split="train")

print(f"Train samples: {len(train_dataset)}")
print(f"Eval samples: {len(eval_dataset)}")

# ============== 프롬프트 포맷 ==============
def format_prompt(example):
    """Alpaca 스타일 프롬프트 생성"""
    if example.get("input", ""):
        text = f"""### Instruction:
{example['instruction']}

### Input:
{example['input']}

### Response:
{example['output']}"""
    else:
        text = f"""### Instruction:
{example['instruction']}

### Response:
{example['output']}"""
    return {"text": text}

train_dataset = train_dataset.map(format_prompt)
eval_dataset = eval_dataset.map(format_prompt)

# ============== 학습 설정 ==============
training_args = TrainingArguments(
    output_dir=OUTPUT_DIR,
    num_train_epochs=3,
    per_device_train_batch_size=2,
    per_device_eval_batch_size=2,
    gradient_accumulation_steps=8,
    # effective batch size = 2 * 8 = 16
    
    learning_rate=2e-4,
    lr_scheduler_type="cosine",
    warmup_ratio=0.03,
    
    logging_steps=10,
    save_strategy="steps",
    save_steps=200,
    eval_strategy="steps",
    eval_steps=200,
    
    bf16=True,
    optim="paged_adamw_8bit",
    gradient_checkpointing=True,
    max_grad_norm=0.3,
    
    report_to="none",  # wandb 사용하려면 "wandb"
    # run_name="redteam-llm-v1",
)

# ============== 트레이너 ==============
trainer = SFTTrainer(
    model=model,
    train_dataset=train_dataset,
    eval_dataset=eval_dataset,
    tokenizer=tokenizer,
    args=training_args,
    dataset_text_field="text",
    max_seq_length=2048,
    packing=True,
)

# ============== 학습 시작 ==============
print("\n" + "=" * 50)
print("Starting training...")
print("=" * 50 + "\n")

trainer.train()

# ============== 저장 ==============
print("\n" + "=" * 50)
print("Saving model...")
print("=" * 50)

trainer.save_model(f"{OUTPUT_DIR}/final")
tokenizer.save_pretrained(f"{OUTPUT_DIR}/final")

print(f"\n✅ Training complete!")
print(f"📁 Model saved to: {OUTPUT_DIR}/final")
