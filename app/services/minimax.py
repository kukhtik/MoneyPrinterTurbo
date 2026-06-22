"""
MiniMax Video Generation Service (Hailuo AI)
Free video generation with good quality.
https://api.minimax.io/
"""

import os
import time
import requests
import json
from typing import Optional, Dict, Any

from app.config import config


class MiniMaxService:
    """Service for interacting with MiniMax (Hailuo) Video Generation API."""
    
    def __init__(self):
        self.api_key = config.app.get("minimax_api_key", "")
        self.base_url = "https://api.minimax.io/v1"
        
    def generate_video(
        self, 
        prompt: str, 
        duration: int = 6,
        resolution: str = "720P"
    ) -> Dict[str, Any]:
        """
        Generate video using MiniMax (Hailuo).
        
        Args:
            prompt: Text description for video generation
            duration: Video duration in seconds (3, 6, or 10)
            resolution: Video quality (720P or 1080P)
            
        Returns:
            dict with task_id for polling
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # Map resolution
        res_map = {"720P": "768P", "768P": "768P", "1080P": "1080P", "9:16": "768P", "16:9": "1080P", "1:1": "768P"}
        final_res = res_map.get(resolution, "720P")
        
        # Map duration
        duration_map = {3: 3, 5: 5, 6: 6, 10: 10}
        final_duration = duration_map.get(duration, 6)
        
        payload = {
            "model": "MiniMax-Hailuo-2.3",
            "prompt": prompt,
            "duration": final_duration,
            "resolution": final_res
        }
        
        response = requests.post(
            f"{self.base_url}/video_generation",
            headers=headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            base_resp = data.get("base_resp", {})
            if base_resp.get("status_code") == 0:
                return {
                    "task_id": data.get("task_id", ""),
                    "status": "processing",
                    "message": "Video generation started"
                }
            else:
                raise Exception(f"MiniMax error: {base_resp.get('status_msg', 'Unknown')}")
        else:
            raise Exception(f"MiniMax API error: {response.status_code} - {response.text}")
    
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
        
        payload = {
            "task_id": task_id
        }
        
        response = requests.post(
            f"{self.base_url}/video_generation/query",
            headers=headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            base_resp = data.get("base_resp", {})
            
            if base_resp.get("status_code") != 0:
                return {
                    "task_id": task_id,
                    "state": "failed",
                    "error": base_resp.get("status_msg", "Unknown error")
                }
            
            # Check task status
            status = data.get("task_status", "")
            progress = data.get("process_percentage", 0)
            
            result = {
                "task_id": task_id,
                "state": status,
                "progress": progress,
                "status_msg": base_resp.get("status_msg", "")
            }
            
            # If completed, get video URL
            if status == "SUCCESS":
                # Get the video URL from response data
                videos = data.get("videos", [])
                if videos:
                    result["video_url"] = videos[0].get("url", "")
                    result["progress"] = 100
                else:
                    # Try alternative field
                    result["video_url"] = data.get("video_url", "")
                    
            elif status == "FAILED":
                result["error"] = data.get("failed_reason", "Generation failed")
                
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
_minimax_service: Optional[MiniMaxService] = None


def get_minimax_service() -> MiniMaxService:
    """Get or create MiniMax service singleton."""
    global _minimax_service
    if _minimax_service is None:
        _minimax_service = MiniMaxService()
    return _minimax_service