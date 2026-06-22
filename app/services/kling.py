"""
Kling AI Video Generation Service
Integrates with Kling AI API for high-quality video generation.
"""

import os
import time
import requests
import hashlib
import hmac
import json
from datetime import datetime
from loguru import logger
from app.config import config


class KlingService:
    def __init__(self):
        self.access_key = config.app.get("kling_access_key", "")
        self.secret_key = config.app.get("kling_secret_key", "")
        self.base_url = "https://api.klingai.com/v1"
        
    def _get_auth_headers(self):
        """Generate authentication headers for Kling AI API."""
        timestamp = str(int(time.time()))
        
        # Sign the request body
        body = f'{{"duration":5}}'  # placeholder
        sign_string = f"{self.access_key}{timestamp}{body}"
        signature = hashlib.sha256(sign_string.encode()).hexdigest()
        
        return {
            "Authorization": f"Bearer {self.access_key}",
            "X-Auth-Timestamp": timestamp,
            "X-Auth-Signature": signature,
            "X-Auth-Version": "v1"
        }
    
    def generate_video(self, prompt: str, duration: int = 5, aspect_ratio: str = "9:16") -> dict:
        """
        Generate a video using Kling AI.
        
        Args:
            prompt: Text description for video generation
            duration: Video duration in seconds (5 or 10)
            aspect_ratio: Aspect ratio (9:16, 16:9, 1:1)
            
        Returns:
            dict with video_url and task_id
        """
        if not self.access_key or not self.secret_key:
            raise ValueError("Kling AI credentials not configured")
        
        endpoint = f"{self.base_url}/videos/text2video"
        headers = self._get_auth_headers()
        
        payload = {
            "prompt": prompt,
            "duration": duration,
            "aspect_ratio": aspect_ratio,
            "mode": "pro"
        }
        
        logger.info(f"[Kling AI] Generating video: {prompt[:100]}...")
        
        try:
            response = requests.post(endpoint, json=payload, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            logger.info(f"[Kling AI] Task created: {data.get('task_id', 'unknown')}")
            return {
                "task_id": data.get("task_id", ""),
                "status": "processing"
            }
            
        except Exception as e:
            logger.error(f"[Kling AI] Generation failed: {str(e)}")
            raise
    
    def check_status(self, task_id: str) -> dict:
        """
        Check the status of a video generation task.
        
        Returns:
            dict with status, video_url (when ready), etc.
        """
        endpoint = f"{self.base_url}/videos/text2video/{task_id}"
        headers = self._get_auth_headers()
        
        try:
            response = requests.get(endpoint, headers=headers, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            status = data.get("status", "unknown")
            video_url = data.get("video_url", "")
            
            return {
                "task_id": task_id,
                "status": status,
                "video_url": video_url,
                "task_info": data
            }
            
        except Exception as e:
            logger.error(f"[Kling AI] Status check failed: {str(e)}")
            return {"task_id": task_id, "status": "error", "error": str(e)}
    
    def wait_for_completion(self, task_id: str, max_wait: int = 300, poll_interval: int = 10) -> dict:
        """
        Wait for video generation to complete.
        
        Args:
            task_id: Kling AI task ID
            max_wait: Maximum wait time in seconds
            poll_interval: Poll interval in seconds
            
        Returns:
            dict with video_url when complete
        """
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            status_result = self.check_status(task_id)
            status = status_result.get("status", "unknown")
            
            logger.info(f"[Kling AI] Task {task_id}: {status}")
            
            if status == "succeed":
                return status_result
            elif status in ["failed", "error"]:
                raise Exception(f"Video generation failed: {status_result.get('error', 'unknown')}")
            
            time.sleep(poll_interval)
        
        raise Exception(f"Video generation timeout after {max_wait} seconds")
    
    def download_video(self, video_url: str, save_path: str) -> str:
        """
        Download generated video to local path.
        
        Returns:
            Local file path
        """
        logger.info(f"[Kling AI] Downloading video from {video_url}")
        
        response = requests.get(video_url, timeout=300, stream=True)
        response.raise_for_status()
        
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        
        with open(save_path, 'wb') as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        
        logger.info(f"[Kling AI] Video saved to {save_path}")
        return save_path
    
    def generate_and_download(self, prompt: str, save_dir: str, duration: int = 5) -> str:
        """
        Full pipeline: generate video and download to local storage.
        
        Returns:
            Local video file path
        """
        # Start generation
        result = self.generate_video(prompt, duration=duration)
        task_id = result["task_id"]
        
        # Wait for completion
        completion = self.wait_for_completion(task_id)
        video_url = completion["video_url"]
        
        # Download
        filename = f"kling_{task_id}.mp4"
        save_path = os.path.join(save_dir, filename)
        
        return self.download_video(video_url, save_path)


# Singleton instance
_kling_service = None

def get_kling_service() -> KlingService:
    global _kling_service
    if _kling_service is None:
        _kling_service = KlingService()
    return _kling_service