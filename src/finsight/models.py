"""Optional local LLM backends. Rule mode has no model download."""
import json, os, re
import requests

def parse_json(text):
    text=text.strip()
    if text.startswith("```"):
        text=re.sub(r"^```(?:json)?\s*|\s*```$","",text,flags=re.I)
    obj=json.loads(text)
    if not isinstance(obj,dict): raise ValueError("Expected JSON object")
    return obj

class RuleBackend:
    name="rules"
    def generate(self,system,payload):
        raise NotImplementedError("Deterministic mode uses dedicated routing/extraction.")

class OllamaBackend:
    name="ollama"
    def __init__(self):
        self.url=os.getenv("FINSIGHT_OLLAMA_URL","http://127.0.0.1:11434").rstrip("/")
        self.model=os.getenv("FINSIGHT_OLLAMA_MODEL","qwen2.5:3b")
        self.timeout=int(os.getenv("FINSIGHT_TIMEOUT","120"))
    def generate(self,system,payload):
        return self._generate(system,payload,"json",700)

    def generate_structured(self,system,payload,response_model):
        # The JSON grammar constrains field names and types as well as JSON syntax.
        schema=response_model.model_json_schema()
        # Require every top-level field, even those with application defaults.
        schema["required"]=list(schema.get("properties",{}))
        is_planner="allowed_metrics" in payload and "metrics" in schema.get("properties",{})
        if is_planner:
            allowed=list(payload["allowed_metrics"])
            metric_schema=schema["properties"]["metrics"]
            if allowed:
                metric_schema["items"]["enum"]=allowed
                metric_schema["maxItems"]=min(metric_schema.get("maxItems",8),len(allowed))
            else:
                # An empty enum is invalid JSON Schema. Constrain the whole array.
                metric_schema["maxItems"]=0
        # Limit the single-metric fallback schema to the shortlist and a real
        # abstention choice. Intersect against the schema's approved enum.
        if "metric_choices" in payload and "metric" in schema.get("properties",{}):
            prop=schema["properties"]["metric"]
            allowed=set(prop.get("enum",[]))
            choices=list(dict.fromkeys(m for m in payload["metric_choices"] if m in allowed))
            if "clarify" not in choices or len(choices)<2:
                raise ValueError("Invalid semantic metric choices")
            prop["enum"]=choices
        return self._generate(system,payload,schema,256 if is_planner or "metric_catalog" in payload else 700)

    def _generate(self,system,payload,output_format,max_tokens):
        response=requests.post(self.url+"/api/chat",json={"model":self.model,"stream":False,"format":output_format,
           "messages":[{"role":"system","content":system},{"role":"user","content":json.dumps(payload,ensure_ascii=False)}],
           "options":{"temperature":0,"num_ctx":6144,"num_predict":max_tokens}},timeout=(5,self.timeout))
        response.raise_for_status(); return parse_json(response.json()["message"]["content"])

class HFBackend:
    name="hf"
    def __init__(self):
        import torch
        from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
        self.torch=torch; self.model_id=os.getenv("FINSIGHT_HF_MODEL","Qwen/Qwen2.5-7B-Instruct")
        self.tok=AutoTokenizer.from_pretrained(self.model_id,revision=os.getenv("FINSIGHT_HF_REVISION") or None)
        kwargs={"revision":os.getenv("FINSIGHT_HF_REVISION") or None}
        if torch.cuda.is_available():
            kwargs.update(device_map="auto",quantization_config=BitsAndBytesConfig(load_in_4bit=True,
                 bnb_4bit_quant_type="nf4",bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.float16))
        elif "7B" in self.model_id.upper():
            raise RuntimeError("7B HF backend requires GPU in this implementation. Choose 1.5B or Ollama on CPU.")
        self.model=AutoModelForCausalLM.from_pretrained(self.model_id,**kwargs).eval()
    def generate(self,system,payload):
        msgs=[{"role":"system","content":system},{"role":"user","content":json.dumps(payload,ensure_ascii=False)}]
        prompt=self.tok.apply_chat_template(msgs,tokenize=False,add_generation_prompt=True)
        batch=self.tok(prompt,return_tensors="pt").to(self.model.device)
        if batch.input_ids.shape[1]>5632: raise ValueError("LLM context exceeds budget; narrow question")
        with self.torch.inference_mode():
            out=self.model.generate(**batch,max_new_tokens=700,do_sample=False,pad_token_id=self.tok.eos_token_id)
        return parse_json(self.tok.decode(out[0,batch.input_ids.shape[1]:],skip_special_tokens=True))

def get_backend(name):
    if name=="rules": return RuleBackend()
    if name=="ollama": return OllamaBackend()
    if name=="hf": return HFBackend()
    raise ValueError("Unknown model backend")
