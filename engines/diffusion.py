"""GPU-only worker; imports torch and diffusers only when launched."""
from __future__ import annotations

import gc
import inspect
import json
import sys
from pathlib import Path
from PIL import Image, ImageOps

def report(fraction, detail):
    print("AF_PROGRESS " + json.dumps([fraction, detail]), flush=True)

def configure_pipeline(pipe, offload, torch):
    if hasattr(pipe.vae, "enable_tiling"):
        pipe.vae.enable_tiling()
    if hasattr(pipe.vae, "enable_slicing"):
        pipe.vae.enable_slicing()
    if offload == "group":
        if not hasattr(pipe, "enable_group_offload"):
            raise RuntimeError("Installed Diffusers does not support group offload; select sequential or model.")
        pipe.enable_group_offload(onload_device=torch.device("cuda"), offload_device=torch.device("cpu"), offload_type="leaf_level")
    elif offload == "sequential":
        pipe.enable_sequential_cpu_offload()
    elif offload == "model":
        pipe.enable_model_cpu_offload()
    else:
        pipe.to("cuda")

def denoise_callback(steps):
    def callback(pipe, step, timestep, kwargs):
        report(.12 + .8*(step+1)/steps, f"Denoising step {step+1}/{steps}")
        return kwargs
    return callback

def quantized_transformer(cls, model, mode, dtype, gguf_file=None):
    if mode in {"int4", "int8"}:
        from diffusers import BitsAndBytesConfig
        config = BitsAndBytesConfig(load_in_4bit=mode=="int4",load_in_8bit=mode=="int8",
                                    bnb_4bit_compute_dtype=dtype, bnb_4bit_quant_type="nf4")
        return cls.from_pretrained(model, subfolder="transformer", quantization_config=config,
                                   torch_dtype=dtype, local_files_only=True)
    if mode == "gguf":
        from diffusers import GGUFQuantizationConfig
        if not gguf_file or not Path(gguf_file).is_file():
            raise ValueError("GGUF mode requires a compatible local transformer GGUF file.")
        return cls.from_single_file(gguf_file, config=str(Path(model)/"transformer"),
                                    quantization_config=GGUFQuantizationConfig(compute_dtype=dtype),
                                    torch_dtype=dtype, local_files_only=True)
    if mode == "fp8":
        # FP8 storage with layerwise casting, not native FP8 matmul.
        import torch
        t = cls.from_pretrained(model, subfolder="transformer", torch_dtype=dtype, local_files_only=True)
        t.enable_layerwise_casting(storage_dtype=torch.float8_e4m3fn, compute_dtype=dtype)
        return t
    return None

def render(request):
    import torch
    from diffusers import FluxPipeline, FluxImg2ImgPipeline, FluxTransformer2DModel, WanPipeline, WanImageToVideoPipeline, WanTransformer3DModel, AutoencoderKLWan
    from diffusers.utils import export_to_video
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA PyTorch not available in the diffusion worker. Choose CPU motion or install CUDA PyTorch.")
    model = str(Path(request["model"]).resolve())
    if not (Path(model)/"model_index.json").exists():
        raise RuntimeError(f"Missing Diffusers model: {model}. Download it first with scripts/download_models.py.")
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    args = {"torch_dtype": dtype, "local_files_only": True}
    steps = int(request["steps"])
    report(.03, "Loading local model weights")
    is_flux = request["kind"]=="flux"
    transformer_cls = FluxTransformer2DModel if is_flux else WanTransformer3DModel
    transformer = quantized_transformer(transformer_cls, model, request.get("quantization","none"), dtype, request.get("gguf"))
    if transformer is not None:
        args["transformer"] = transformer
    if is_flux:
        cls = FluxImg2ImgPipeline if request.get("start") else FluxPipeline
    else:
        cls = WanImageToVideoPipeline if request.get("start") else WanPipeline
        args["vae"] = AutoencoderKLWan.from_pretrained(model, subfolder="vae", torch_dtype=torch.float32, local_files_only=True)
        if request.get("start"):
            args.update(expand_timesteps=True, image_encoder=None, image_processor=None)
    pipe = cls.from_pretrained(model, **args)
    if request.get("lora"):
        lora = Path(request["lora"])
        if lora.suffix != ".safetensors" or not lora.is_file():
            raise ValueError("A local compatible .safetensors LoRA is required.")
        pipe.load_lora_weights(str(lora.parent), weight_name=lora.name, local_files_only=True, adapter_name="anime")
        pipe.set_adapters(["anime"], adapter_weights=[request.get("lora_weight",1)])
    configure_pipeline(pipe, request.get("offload","model"), torch)
    w, h = request["width"], request["height"]
    kwargs = dict(prompt=request["prompt"], width=w, height=h, num_inference_steps=steps,
                  generator=torch.Generator(device="cpu").manual_seed(request["seed"]),
                  callback_on_step_end=denoise_callback(steps))
    if request.get("start"):
        kwargs["image"] = ImageOps.fit(Image.open(request["start"]).convert("RGB"), (w,h))
    if is_flux:
        kwargs["guidance_scale"] = 0
        kwargs["max_sequence_length"] = 256
        if request.get("start"):
            kwargs["strength"] = request.get("strength", .65)
    else:
        kwargs.update(num_frames=request["frames"], guidance_scale=request["cfg"], negative_prompt=request["negative"])
        if request.get("end"):
            if "last_image" not in inspect.signature(pipe.__call__).parameters:
                raise ValueError("This version of Wan does not offer end-frame conditioning; choose LTX or CPU motion.")
            kwargs["last_image"] = ImageOps.fit(Image.open(request["end"]).convert("RGB"), (w,h))
    with torch.inference_mode():
        result = pipe(**kwargs)
        if is_flux:
            result.images[0].save(request["output"])
        else:
            export_to_video(result.frames[0], request["output"], fps=request["fps"])
    del result, pipe, transformer
    gc.collect()
    torch.cuda.empty_cache()
    report(1, "AI render completed")

if __name__ == "__main__":
    render(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")))
