#!/usr/bin/env python3
"""
F1 Agent CLI - Simple streaming command-line interface.
Displays agent responses as they're processed.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from typing import AsyncIterator

import httpx


class F1AgentCLI:
    """CLI client for the F1 Agent API."""

    def __init__(self, base_url: str = "http://localhost:8000"):
        self.base_url = base_url

    async def health_check(self) -> bool:
        """Check if the API server is healthy."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(f"{self.base_url}/health")
                return response.status_code == 200
        except Exception:
            return False

    async def stream_response(self, message: str):
        """Stream and display response from the API."""
        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                async with client.stream(
                    "POST", f"{self.base_url}/chat/stream", json={"message": message}
                ) as response:
                    if response.status_code != 200:
                        error_text = await response.aread()
                        print(f"Error: {error_text.decode()}", file=sys.stderr)
                        return False

                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            try:
                                event = json.loads(line[6:])
                                self._handle_event(event)
                            except json.JSONDecodeError:
                                continue
                    return True
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return False

    def _handle_event(self, event: dict):
        """Handle and display an event from the stream."""
        event_type = event.get("type")

        if event_type == "start":
            print("[Processing...]", file=sys.stderr)
        elif event_type == "route":
            print(f"[Route: {event.get('route')}]", file=sys.stderr)
        elif event_type == "partial":
            agent = event.get("agent", "")
            text = event.get("text", "")
            if text:
                print(f"[{agent}] {text}")
        elif event_type == "final":
            text = event.get("text", "")
            if text:
                print(text)
        elif event_type == "complete":
            pass
        elif event_type == "error":
            print(f"Error: {event.get('error')}", file=sys.stderr)

    async def regular_response(self, message: str) -> bool:
        """Get a regular (non-streaming) response."""
        try:
            async with httpx.AsyncClient(timeout=300.0) as client:
                response = await client.post(
                    f"{self.base_url}/chat", json={"message": message}
                )
                if response.status_code == 200:
                    data = response.json()
                    print(data.get("reply", "No response"))
                    return True
                else:
                    print(f"Error: {response.status_code}", file=sys.stderr)
                    if response.text:
                        try:
                            error_data = response.json()
                            print(
                                f"  {error_data.get('detail', response.text)}",
                                file=sys.stderr,
                            )
                        except:
                            print(f"  {response.text}", file=sys.stderr)
                    return False
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return False


async def interactive_mode(cli: F1AgentCLI):
    """Run interactive CLI mode."""
    print("F1 Agent CLI - Interactive Mode")
    print("=" * 50)
    print("Commands:")
    print("  /quit     - Exit")
    print("  /health   - Check API status")
    print("  /help     - Show this help")
    print()

    while True:
        try:
            user_input = input(">> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        if user_input.lower() == "/quit":
            print("Goodbye!")
            break

        if user_input.lower() == "/health":
            healthy = await cli.health_check()
            status = "[OK]" if healthy else "[UNAVAILABLE]"
            print(f"API Status: {status}")
            continue

        if user_input.lower() == "/help":
            print(
                """
Commands:
  /quit     - Exit the CLI
  /health   - Check API health
  /help     - Show this help message

Or just type your F1 question and press Enter!
"""
            )
            continue

        # Stream the response
        print()
        await cli.stream_response(user_input)
        print()


async def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="F1 Agent CLI - Ask Formula 1 questions with streaming responses",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py "Who won the 2024 F1 championship?"
  python cli.py --interactive
  python cli.py --health-check
  python cli.py --url http://example.com:8000 "What is DRS?"
""",
    )
    parser.add_argument(
        "query",
        nargs="?",
        help="Question to ask (optional, interactive mode if not provided)",
    )
    parser.add_argument(
        "-u",
        "--url",
        default="http://localhost:8000",
        help="API server URL (default: http://localhost:8000)",
    )
    parser.add_argument(
        "-i",
        "--interactive",
        action="store_true",
        help="Start in interactive mode",
    )
    parser.add_argument(
        "--no-stream",
        action="store_true",
        help="Disable streaming (get full response at once)",
    )
    parser.add_argument(
        "--health-check",
        action="store_true",
        help="Check API health and exit",
    )

    args = parser.parse_args()

    cli = F1AgentCLI(base_url=args.url)

    try:
        if args.health_check:
            healthy = await cli.health_check()
            status = "[OK]" if healthy else "[UNAVAILABLE]"
            print(f"API Status: {status}")
            return 0 if healthy else 1

        if args.interactive or (not args.query):
            await interactive_mode(cli)
            return 0

        # Single query mode
        print(f"Query: {args.query}")
        print("-" * 50)

        if args.no_stream:
            success = await cli.regular_response(args.query)
        else:
            success = await cli.stream_response(args.query)

        print("-" * 50)
        return 0 if success else 1

    except KeyboardInterrupt:
        print("\nInterrupted!")
        return 1
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
