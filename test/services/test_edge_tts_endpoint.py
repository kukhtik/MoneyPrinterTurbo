import unittest

import edge_tts.communicate as edge_tts_communicate
import edge_tts.constants as edge_tts_constants

from app.services import voice


class TestEdgeTtsEndpointPatch(unittest.TestCase):
    def test_patch_points_at_the_current_edge_endpoint(self):
        self.assertTrue(
            getattr(edge_tts_constants, "WSS_URL").startswith(
                "wss://api.msedgeservices.com/tts/cognitiveservices/websocket/v1"
            )
        )
        self.assertTrue(
            getattr(edge_tts_communicate, "WSS_URL").startswith(
                "wss://api.msedgeservices.com/tts/cognitiveservices/websocket/v1"
            )
        )
        self.assertIn("Ocp-Apim-Subscription-Key=", voice._EDGE_TTS_WSS_URL)


if __name__ == "__main__":
    unittest.main()
