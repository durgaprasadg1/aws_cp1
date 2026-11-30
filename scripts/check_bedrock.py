"""Verify Bedrock model availability in BEDROCK_REGION before enabling features.
Usage: python scripts/check_bedrock.py"""
import os
import boto3

region = os.environ.get("BEDROCK_REGION", "us-east-1")
b = boto3.client("bedrock", region_name=region)
wanted = [os.environ.get("EMBED_TEXT_MODEL_ID", "amazon.titan-embed-text-v2:0"),
          os.environ.get("EMBED_IMAGE_MODEL_ID", "amazon.titan-embed-image-v1"),
          os.environ.get("LLM_MODEL_ID", "amazon.nova-micro-v1:0")]
have = {m["modelId"] for m in b.list_foundation_models()["modelSummaries"]}
for m in wanted:
    print(("OK      " if m in have else "MISSING ") + m)
print("\nMISSING => (a) request model access in the Bedrock console, (b) pick another region via BEDROCK_REGION,"
      "\n(c) for Nova use an inference-profile id such as us.amazon.nova-micro-v1:0, or"
      "\n(d) set ENABLE_IMAGE_EMBEDDINGS=false / ENABLE_LLM_EVAL=false for the documented text-only/rules fallback.")
