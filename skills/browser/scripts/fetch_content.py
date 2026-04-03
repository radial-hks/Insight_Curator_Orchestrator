#!/usr/bin/env python3
"""Browser Executor - Fetches full article content using Playwright.

Uses headless Chromium with stealth techniques to extract article text.
Falls back gracefully when content cannot be fetched.
"""

import asyncio
import logging
from typing import Optional

logger = logging.getLogger("insight_curator")


class BrowserExecutor:
    """Fetches full article content using headless browser."""

    MAX_CONCURRENT = 3
    CIRCUIT_BREAKER_THRESHOLD = 3  # consecutive failures per domain

    def __init__(
        self,
        headless: bool = True,
        timeout: int = 30,
        max_concurrent: int = 3,
    ):
        self.headless = headless
        self.timeout = timeout * 1000  # Playwright uses milliseconds
        self.max_concurrent = max_concurrent
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._domain_failures: dict[str, int] = {}
        self._browser = None
        self._playwright = None

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *args):
        await self.close()

    async def start(self):
        """Launch browser instance."""
        from playwright.async_api import async_playwright

        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
        )

    async def close(self):
        """Close browser and playwright."""
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def fetch_article(self, url: str) -> Optional[str]:
        """
        Fetch and extract article content from URL.

        Args:
            url: Article URL

        Returns:
            Extracted article text as markdown, or None on failure
        """
        from urllib.parse import urlparse

        domain = urlparse(url).netloc

        # Circuit breaker: skip domains with too many failures
        if self._domain_failures.get(domain, 0) >= self.CIRCUIT_BREAKER_THRESHOLD:
            logger.debug("Skipping %s (circuit breaker open)", domain)
            return None

        async with self._semaphore:
            try:
                content = await self._fetch_with_timeout(url)
                # Reset failure counter on success
                self._domain_failures[domain] = 0
                return content
            except Exception as e:
                self._domain_failures[domain] = (
                    self._domain_failures.get(domain, 0) + 1
                )
                logger.warning("Failed to fetch %s: %s", url, e)
                return None

    async def _fetch_with_timeout(self, url: str) -> Optional[str]:
        """Fetch page content with timeout."""
        context = await self._browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
            java_script_enabled=True,
        )

        try:
            page = await context.new_page()

            # Block heavy resources to speed up loading
            await page.route(
                "**/*.{png,jpg,jpeg,gif,svg,webp,ico,woff,woff2,ttf,eot,css}",
                lambda route: route.abort(),
            )

            # Navigate
            await page.goto(
                url, wait_until="domcontentloaded", timeout=self.timeout
            )

            # Wait a bit for lazy-loaded content
            await page.wait_for_timeout(1000)

            # Try to extract with Readability.js-like heuristic
            content = await self._extract_content(page)
            return content

        finally:
            await context.close()

    async def _extract_content(self, page) -> Optional[str]:
        """Extract article content from page using JS heuristics."""
        result = await page.evaluate(
            r"""() => {
            // Try common article selectors first
            const selectors = [
                'article',
                '[role="main"]',
                '.post-content',
                '.article-content',
                '.entry-content',
                '.content-body',
                '#article-body',
                'main',
            ];

            let element = null;
            for (const sel of selectors) {
                element = document.querySelector(sel);
                if (element && element.textContent.trim().length > 200) break;
                element = null;
            }

            // Fallback: largest text block in body
            if (!element) {
                const paragraphs = document.querySelectorAll('p');
                if (paragraphs.length > 0) {
                    // Find parent with most paragraph children
                    const parents = new Map();
                    paragraphs.forEach(p => {
                        const parent = p.parentElement;
                        if (parent) {
                            const count = (parents.get(parent) || 0) + 1;
                            parents.set(parent, count);
                        }
                    });
                    let maxCount = 0;
                    parents.forEach((count, el) => {
                        if (count > maxCount) {
                            maxCount = count;
                            element = el;
                        }
                    });
                }
            }

            if (!element) return null;

            // Extract text with basic formatting
            const lines = [];
            const children = element.querySelectorAll(
                'h1,h2,h3,h4,h5,h6,p,li,pre,blockquote'
            );

            for (const child of children) {
                const tag = child.tagName.toLowerCase();
                const text = child.textContent.trim();
                if (!text) continue;

                if (tag.startsWith('h')) {
                    const level = parseInt(tag[1]);
                    lines.push('#'.repeat(level) + ' ' + text);
                } else if (tag === 'li') {
                    lines.push('- ' + text);
                } else if (tag === 'pre') {
                    lines.push('```\n' + text + '\n```');
                } else if (tag === 'blockquote') {
                    lines.push('> ' + text);
                } else {
                    lines.push(text);
                }
                lines.push('');
            }

            return lines.join('\n');
        }"""
        )

        if result and len(result.strip()) > 100:
            return result.strip()
        return None

    async def fetch_batch(
        self, urls: list[str]
    ) -> dict[str, Optional[str]]:
        """
        Fetch multiple URLs concurrently.

        Args:
            urls: List of URLs to fetch

        Returns:
            Dict mapping URL to extracted content (or None)
        """
        tasks = [self.fetch_article(url) for url in urls]
        results = await asyncio.gather(*tasks)
        return dict(zip(urls, results))


async def main():
    """Run browser executor standalone."""
    import sys

    url = sys.argv[1] if len(sys.argv) > 1 else "https://example.com"

    async with BrowserExecutor(headless=True, timeout=30) as browser:
        content = await browser.fetch_article(url)

        if content:
            print(f"Fetched {len(content)} chars:")
            print(content[:1000])
        else:
            print("No content fetched")


if __name__ == "__main__":
    asyncio.run(main())
