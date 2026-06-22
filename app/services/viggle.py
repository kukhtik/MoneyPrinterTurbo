"""
Viggle AI Video Generation Service
Integrates with Viggle API for character animation.
https://viggle.ai
API Docs: https://apis.viggle.ai
"""

import os
import time
import requests
import json
from typing import Optional, Dict, Any

from app.config import config


class ViggleService:
    """Service for interacting with Viggle AI API."""
    
    def __init__(self):
        self.api_key = config.app.get("viggle_api_key", "")
        self.base_url = "https://apis.viggle.ai"
        
    def generate_video(
        self, 
        ref_image_path: str = None,
        driving_video_path: str = None,
        ref_url: str = None,
        driving_url: str = None,
        output_path: str = None
    ) -> Dict[str, Any]:
        """
        Generate video using Viggle API.
        
        Args:
            ref_image_path: Path to character reference image (file upload)
            driving_video_path: Path to driving video (file upload)
            ref_url: URL to reference image (alternative to file)
            driving_url: URL to driving video (alternative to file)
            output_path: Path to save output video
            
        Returns:
            dict with job_id or error
        """
        if not self.api_key:
            return {"error": "Viggle API key not configured", "success": False}
            
        headers = {
            "Authorization": f"Bearer {self.api_key}"
        }
        
        try:
            print(f"Viggle: Starting render...")
            
            # Build payload and files
            files = {}
            data = {}
            
            if ref_image_path and os.path.exists(ref_image_path):
                files["ref_image"] = open(ref_image_path, 'rb')
                print(f"  Ref image (file): {ref_image_path}")
            elif ref_url:
                data["ref_image_url"] = ref_url  # API uses ref_image_url
                print(f"  Ref image (url): {ref_url}")
                
            if driving_video_path and os.path.exists(driving_video_path):
                files["driving_video"] = open(driving_video_path, 'rb')
                print(f"  Driving video (file): {driving_video_path}")
            elif driving_url:
                data["driving_video_url"] = driving_url  # API uses driving_video_url
                print(f"  Driving video (url): {driving_url}")
            
            if not files and not data:
                return {"error": "No input provided (need file or URL)", "success": False}
            
            # Add mode if specified
            if "ref_url" in data:
                data["mode"] = "full_pipeline"
            
            print(f"Viggle: Sending request...")
            response = requests.post(
                f"{self.base_url}/api/render",
                headers=headers,
                data=data if data else None,
                files=files if files else None,
                timeout=120
            )
            
            # Close file handles
            for f in files.values():
                f.close()
            
            if response.status_code != 200:
                return {"error": f"HTTP {response.status_code}: {response.text[:200]}", "success": False}
            
            result = response.json()
            job_id = result.get('job_id')
            print(f"Viggle: Job created: {job_id}")
            return {"success": True, "job_id": job_id}
            
        except Exception as e:
            return {"error": str(e), "success": False}
    
    def check_status(self, job_id: str) -> Dict[str, Any]:
        """Check generation status."""
        if not self.api_key:
            return {"status": "error", "error": "API key not configured"}
            
        headers = {
            "Authorization": f"Bearer {self.api_key}"
        }
        
        try:
            # Use poll endpoint
            response = requests.get(
                f"{self.base_url}/api/render/{job_id}/poll",
                headers=headers,
                timeout=15
            )
            
            if response.status_code == 200:
                return response.json()
            return {"status": "error", "error": f"HTTP {response.status_code}"}
            
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def poll_and_download(
        self,
        job_id: str,
        output_path: str,
        poll_interval: int = 3,
        max_wait: int = 600
    ) -> Optional[str]:
        """
        Poll for completion and download video.
        
        Args:
            job_id: Job ID from generate_video
            output_path: Path to save video
            poll_interval: Seconds between polls
            max_wait: Max seconds to wait
            
        Returns:
            Path to downloaded video or None
        """
        print(f"Viggle: Polling job {job_id}...")
        start_time = time.time()
        
        while time.time() - start_time < max_wait:
            status = self.check_status(job_id)
            
            if status.get("status") == "complete":
                cdn_url = status.get("cdn_url")
                if cdn_url:
                    print(f"Viggle: Downloading from {cdn_url}")
                    response = requests.get(cdn_url, timeout=300)
                    if response.status_code == 200:
                        os.makedirs(os.path.dirname(output_path), exist_ok=True)
                        with open(output_path, 'wb') as f:
                            f.write(response.content)
                        print(f"Viggle: Saved to {output_path}")
                        return output_path
                    else:
                        return None
                return None
                
            elif status.get("status") == "failed":
                print(f"Viggle: Job failed: {status.get('error', 'Unknown')}")
                return None
            
            print(f"  Status: {status.get('status', 'unknown')}... waiting")
            time.sleep(poll_interval)
        
        print(f"Viggle: Timeout after {max_wait}s")
        return None
    
    def render_and_wait(
        self,
        ref_image_path: str,
        driving_video_path: str,
        output_path: str
    ) -> Optional[str]:
        """Complete workflow: render + poll + download."""
        result = self.generate_video(ref_image_path, driving_video_path, output_path)
        
        if not result.get("success"):
            print(f"Viggle: Failed to start render: {result.get('error')}")
            return None
        
        return self.poll_and_download(result["job_id"], output_path)