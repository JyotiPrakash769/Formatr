"""Code translation with Claude.

Only runs when the user has added their own Anthropic API key in Settings; the code
they paste is then sent to Anthropic's API (the only FORMATR feature that leaves the PC).
"""
import anthropic

MODEL = "claude-opus-5-5"
LANG_NAMES = {"java": "Java", "python": "Python", "javascript": "JavaScript", "cpp": "C++",
              "typescript": "TypeScript", "csharp": "C#", "go": "Go", "rust": "Rust"}
MAX_INPUT_CHARS = 200_000

SYSTEM = (
    "You translate source code between programming languages. Produce idiomatic code in the "
    "target language that behaves the same as the input: keep names, structure and comments where "
    "they still make sense, use the target language's standard library, and include a runnable "
    "entry point if the input had one. Reply with only the translated code, with no Markdown code "
    "fences and no explanation. If something cannot be translated directly, add a short comment "
    "in the code saying what changed."
)


def translate_code(code: str, source_lang: str, target_lang: str, api_key: str) -> str:
    if not code.strip():
        raise ValueError("Paste some code to translate.")
    if len(code) > MAX_INPUT_CHARS:
        raise ValueError("That's too much code to translate at once. Try a single file or function.")
    src = LANG_NAMES.get(source_lang, source_lang)
    dst = LANG_NAMES.get(target_lang, target_lang)

    client = anthropic.Anthropic(api_key=api_key, timeout=120.0)
    try:
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM,
            output_config={"effort": "medium"},
            # If a safety classifier declines, the API retries on a fallback model automatically
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": f"Translate this {src} code to {dst}:\n\n{code}"}],
        )
    except anthropic.AuthenticationError:
        raise RuntimeError("Your Anthropic API key was rejected. Check it in Settings.")
    except anthropic.PermissionDeniedError:
        raise RuntimeError("Your Anthropic API key isn't allowed to use this model.")
    except anthropic.RateLimitError:
        raise RuntimeError("Anthropic's rate limit was reached. Wait a minute and try again.")
    except anthropic.APIStatusError as e:
        raise RuntimeError(f"Anthropic API error ({e.status_code}): {e.message}")
    except anthropic.APIConnectionError:
        raise RuntimeError("Couldn't reach Anthropic. Check your internet connection.")

    if response.stop_reason == "refusal":
        raise RuntimeError("Claude declined to translate this code.")
    text = "".join(block.text for block in response.content if block.type == "text").strip()
    if response.stop_reason == "max_tokens":
        text += f"\n\n// (Translation stopped early: the {src} code is too long for one pass.)"
    return text
