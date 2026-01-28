import os
import fal_client
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
from dotenv import load_dotenv
import uvicorn
import random

# 1. AUTHENTIFICATION (Section 2 de ta doc)
load_dotenv()
os.environ["FAL_KEY"] = os.getenv("FAL_KEY")

app = FastAPI()

# 2. CONFIGURATION CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- ROUTE PRINCIPALE : GÉNÉRATION DU STORYBOARD ---
@app.post("/generate-storyboard")
async def generate_storyboard(
    prompt: str = Form(...),
    total_duration: float = Form(...),
    num_blocks: int = Form(...),
    content_type: str = Form(...),
    voice_type: str = Form(...),
    aspect_ratio: str = Form(...),
    dynamism: int = Form(...)
):
    print(f"🎬 PRODUCTION LANCÉE - Format: {aspect_ratio} | Style: {content_type}")
    
    # Mapping exact des formats d'image (Section 5 : Schema)
    fal_ratio = "landscape_16_9" if aspect_ratio == "16:9" else "portrait_16_9" if aspect_ratio == "9:16" else "square_hd"
    
    # Mapping du Style pour le Prompt Generator (Section 5 : Schema)
    style_map = {
        "animation": "Animation",
        "education": "Documentary",
        "history": "Cinematic",
        "humour": "Descriptive"
    }
    selected_style = style_map.get(content_type, "Simple")

    # Mapping du Dynamisme vers le Pacing (Section 5 : Schema)
    pacing_val = "Slow burn" if dynamism <= 3 else "Rhythmic pulse" if dynamism <= 7 else "Frantic energy"

    scenes = []
    remaining_time = total_duration

    # --- DANS LA BOUCLE FOR ---
    for i in range(1, num_blocks + 1):
        try:
            print(f"🔄 Plan {i}/{num_blocks} en cours...")

            # ÉTAPE A : OPTIMISATION AVEC CONTEXTE GLOBAL
            # On explique à l'IA qu'elle fait partie d'une séquence de plans
            prompt_instruction = f"""
            Main Story: {prompt}
            This is part {i} of a {num_blocks}-block sequence. 
            Visual Style: {selected_style}
            
            Task: Describe only scene {i}. 
            Ensure visual consistency with previous scenes. 
            If it's an action, continue from the previous movement.
            """
            
            refined_res = fal_client.subscribe(
                "fal-ai/video-prompt-generator", 
                arguments={
                    "input_concept": prompt_instruction,
                    "style": selected_style,
                    "pacing": pacing_val,
                    "model": "google/gemini-2.0-flash-001",
                    "prompt_length": "Long"
                }
            )
            rich_prompt = refined_res.get('output') if refined_res.get('output') else prompt
            
            # ÉTAPE B : CALCUL DURÉE (Section logique)
            if i == num_blocks:
                d = round(remaining_time, 1)
            else:
                d = round(random.uniform(2.0, (remaining_time / (num_blocks - i + 1)) * 1.5), 1)
                remaining_time -= d

            # ÉTAPE C : IMAGE (Fast SDXL - Section 5 de ta doc)
            img_res = fal_client.subscribe(
                "fal-ai/fast-sdxl",
                arguments={
                    "prompt": rich_prompt,
                    "image_size": fal_ratio,
                    "num_images": 1,
                    "enable_safety_checker": True
                }
            )
            img_url = img_res['images'][0]['url']

            # ÉTAPE D : VIDÉO (Luma Dream Machine)
            # Utilise l'image générée comme point de départ
            vid_res = fal_client.subscribe(
                "fal-ai/luma-dream-machine",
                arguments={
                    "prompt": f"{rich_prompt}. High motion.",
                    "image_url": img_url
                }
            )

            scenes.append({
                "id": i,
                "description": rich_prompt,
                "image_url": img_url,
                "video_url": vid_res['video']['url'],
                "duration": d
            })
            
        except Exception as e:
            print(f"❌ Erreur critique sur le plan {i}: {str(e)}")
            # En cas d'erreur sur un plan, on continue pour ne pas bloquer tout le processus
            continue

    print("✅ Storyboard terminé !")
    return {"scenes": scenes}

# --- ROUTE SECONDAIRE : RÉGÉNÉRATION D'UN PLAN UNIQUE ---
@app.post("/regenerate-scene")
async def regenerate_scene(
    prompt: str = Form(...), 
    aspect_ratio: str = Form(...)
):
    print(f"✨ RÉGÉNÉRATION - Nouveau Prompt: {prompt[:50]}...")
    
    fal_ratio = "landscape_16_9" if aspect_ratio == "16:9" else "portrait_16_9"
    
    # 1. Refaire l'image
    img_res = fal_client.subscribe("fal-ai/fast-sdxl", arguments={
        "prompt": prompt, 
        "image_size": fal_ratio
    })
    img_url = img_res['images'][0]['url']
    
    # 2. Refaire la vidéo
    vid_res = fal_client.subscribe("fal-ai/luma-dream-machine", arguments={
        "prompt": prompt, 
        "image_url": img_url
    })
    
    return {
        "description": prompt,
        "image_url": img_url,
        "video_url": vid_res['video']['url']
    }

if __name__ == "__main__":
    print("🚀 Serveur ESAIP en ligne - En attente de requêtes...")
    uvicorn.run(app, host="127.0.0.1", port=8000)