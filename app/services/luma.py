"""
Luma AI Video Generation Service
Integrates with Luma Dream Machine API for high-quality video generation.
https://lumalabs.ai/dream-machine
"""

import os
import time
import requests
import json
from typing import Optional, Dict, Any

from app.config import config


class LumaService:
    """Service for interacting with Luma AI Dream Machine API."""
    
    def __init__(self):
        self.api_key = config.app.get("luma_api_key", "")
        self.base_url = "https://agents.lumalabs.ai/v1"
        
    def generate_video(
        self, 
        prompt: str, 
        duration: int = 5,
        aspect_ratio: str = "9:16"
    ) -> Dict[str, Any]:
        """
        Generate video using Luma Dream Machine.
        
        Args:
            prompt: Text description for video generation
            duration: Video duration in seconds (default 5)
            aspect_ratio: Aspect ratio (9:16, 16:9, 1:1)
            
        Returns:
            dict with task_id for polling
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # Map aspect ratio
        ratio_map = {
            "9:16": "9:16",
            "16:9": "16:9", 
            "1:1": "1:1"
        }
        luma_ratio = ratio_map.get(aspect_ratio, "9:16")
        
        payload = {
            "prompt": prompt,
            "duration": min(duration, 10),  # Max 10 seconds
            "aspect_ratio": luma_ratio,
            "loop": False
        }
        
        response = requests.post(
            f"{self.base_url}/generations",
            headers=headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            return {
                "task_id": data.get("id", ""),
                "status": "processing",
                "message": "Video generation started"
            }
        else:
            raise Exception(f"Luma API error: {response.status_code} - {response.text}")
    
    def get_video_status(self, task_id: str) -> Dict[str, Any]:
        """
        Check status of video generation task.
        
        Args:
            task_id: Task ID from generate_video response
            
        Returns:
            dict with status and video URL if complete
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        response = requests.get(
            f"{self.base_url}/generations/{task_id}",
            headers=headers,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            state = data.get("state", "unknown")
            
            result = {
                "task_id": task_id,
                "state": state,
                "progress": 50 if state == "processing" else 100 if state == "completed" else 0
            }
            
            # If completed, get video URL
            if state == "completed":
                videos = data.get("videos", [])
                if videos:
                    result["video_url"] = videos[0].get("url", "")
                    result["progress"] = 100
                    
            return result
        else:
            return {
                "task_id": task_id,
                "state": "failed",
                "error": f"Status check failed: {response.status_code}"
            }
    
    def download_video(self, url: str, save_path: str) -> bool:
        """
        Download generated video to local path.
        
        Args:
            url: Video URL
            save_path: Local path to save video
            
        Returns:
            True if successful
        """
        response = requests.get(url, timeout=120, stream=True)
        if response.status_code == 200:
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            return True
        return False


# Singleton instance
_luma_service: Optional[LumaService] = None


def get_luma_service() -> LumaService:
    """Get or create Luma service singleton."""
    global _luma_service
    if _luma_service is None:
        _luma_service = LumaService()
    return _luma_service