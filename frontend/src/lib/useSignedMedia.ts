import { useEffect, useState } from "react";

import { mediaApi } from "./api";

/**
 * Exchange an authenticated media path for a short-lived signed URL.
 *
 * `<video src>` and `<a href>` cannot send `X-Api-Key`, so the API signs the
 * path after the normal authenticated token request. Returns `null` until the
 * signature is ready (or when signing fails).
 */
export function useSignedMediaUrl(url: string | null): string | null {
  const [signedUrl, setSignedUrl] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setSignedUrl(null);

    if (!url) return;
    if (url.startsWith("http://") || url.startsWith("https://")) {
      setSignedUrl(url);
      return;
    }

    mediaApi
      .token(url)
      .then((response) => {
        if (!cancelled) setSignedUrl(response.data.url);
      })
      .catch(() => {
        if (!cancelled) setSignedUrl(null);
      });

    return () => {
      cancelled = true;
    };
  }, [url]);

  return signedUrl;
}
