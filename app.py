#!/usr/bin/env python3
"""Simple entry point for Standup Bot V2."""

if __name__ == "__main__":
    from src.main import main
    import asyncio

    asyncio.run(main())
