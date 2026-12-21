import time
import json
import asyncio
import re
from pathlib import Path
from types import SimpleNamespace
from review_engin.config import settings
from review_engin.services.aspect_extractor import extract_aspects
from review_engin.services.rag import answer_product_question

DATASET_PATH = Path(__file__).parent / "golden_dataset.json"
RESULTS_PATH = Path(__file__).parent / "latest_results.json"

REFUSAL_PHRASES = (
    "not enough",
    "do not mention",
    "don't mention",
    "doesn't mention",
    "does not mention",
    "do not contain",
    "don't contain",
    "does not contain",
    "doesn't contain",
    "no information",
    "not mentioned",
    "not provided",
    "cannot answer",
    "can't answer",
    "no mention",
    "not specified",
)


def _snippet_is_grounded(snippet: str, title: str, body: str) -> bool:
    haystack = f"{title} {body}".lower()
    needle = snippet.strip().lower()
    return bool(needle) and needle in haystack


async def run_extraction_eval(cases: list[dict]) -> list[dict]:
    results = []

    for case in cases:
        start = time.perf_counter()
        aspects = await extract_aspects(title=case["title"], body=case["body"])
        latency_ms = round((time.perf_counter() - start) * 1000, 1)

        reasons = []

        if case["expect_empty"]:
            if len(aspects) != 0:
                reasons.append(f"Expected 0 aspects,got {[a.aspect for a in aspects]}")
        else:
            if not aspects:
                reasons.append("Returned 0 aspects")

            for exp in case["expected_aspects"]:
                matched = any(
                    any(kw in a.aspect.lower() for kw in exp["keywords"])
                    and a.sentiment == exp["sentiment"]
                    for a in aspects
                )

                if not matched:
                    reasons.append(
                        f"Missing {exp['keywords']} ({exp['sentiment']});"
                        f"Got {[(a.aspect,a.sentiment) for a in aspects]}"
                    )

            ungrounded = [
                a.snippet
                for a in aspects
                if not _snippet_is_grounded(a.snippet, case["title"], case["body"])
            ]
            if ungrounded:
                reasons.append(f"Ungrounded snippet(s) : {ungrounded}")

        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "passed": len(reasons) == 0,
                "latency_ms": latency_ms,
                "extracted": [a.model_dump() for a in aspects],
                "reasons": reasons,
            }
        )

        await asyncio.sleep(0.5)

    return results


async def run_rag_evals(cases: list[dict]) -> list[dict]:
    results = []

    for case in cases:
        mock_reviews = [SimpleNamespace(**r) for r in case["reviews"]]
        start = time.perf_counter()
        answer = await answer_product_question(
            question=case["question"], reviews=mock_reviews
        )
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        reasons = []

        if not answer:
            reasons.append("Returned empty/None answer.")

        else:
            answer_lower = answer.lower()

            if case["expect_citation"] and not re.search(
                r"\[review\s+\d+]", answer_lower
            ):
                reasons.append("Missing Review[N] citation")

            if case["expect_refusal"] and not any(
                p in answer_lower for p in REFUSAL_PHRASES
            ):
                reasons.append("Expected refusal for unanswerable question")

            if case["must_include_any"] and not any(
                kw.lower() in answer_lower for kw in case["must_include_any"]
            ):
                reasons.append(f"Missing expected terms : {case['must_include_any']}")

            for forbidden in case["must_not_include"]:
                if forbidden.lower() in answer_lower:
                    reasons.append(f"Contained forbidden phrases: '{forbidden}'")

        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "passed": len(reasons) == 0,
                "latency_ms": latency_ms,
                "answer": answer,
                "reasons": reasons,
            }
        )

        await asyncio.sleep(0.5)

    return results


async def main() -> None:
    if not settings.gemini_api_key:
        raise SystemExit(
            "GEMINI_API_KEY is not set. Configure .env before running evals."
        )

    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    print(f"Running golden evlas against model: {settings.gemini_model}\n")

    ext_results = await run_extraction_eval(dataset["extraction_cases"])
    rag_results = await run_rag_evals(dataset["rag_cases"])

    all_results = ext_results + rag_results
    ext_pass = sum(r["passed"] for r in ext_results)
    rag_pass = sum(r["passed"] for r in rag_results)
    total_pass = ext_pass + rag_pass
    avg_latency = round(sum(r["latency_ms"] for r in all_results) / len(all_results), 1)

    print("==== EVAL RESULTS ====")

    for r in all_results:
        status = "PASS" if r["passed"] else "FAIL"
        print(f"[{status}] {r['id']} ({r['latency_ms']} ms)")
        for reason in r["reasons"]:
            print(f"          ->{reason}")

    summary = {
        "model": settings.gemini_model,
        "extraction_score": f"{ext_pass}/{len(ext_results)}",
        "rag_score": f"{rag_pass}/{len(rag_results)}",
        "overall_score": f"{total_pass}/{len(all_results)}",
        "pass_rate_pct": round((total_pass / len(all_results)) * 100, 1),
        "avg_latency_ms": avg_latency,
        "extraction_results": ext_results,
        "rag_results": rag_results,
    }

    RESULTS_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"\nSummary: Extraction {summary['extraction_score']} | "
        f"RAG {summary['rag_score']} | "
        f"Overall {summary['overall_score']} ({summary['pass_rate_pct']}%) | "
        f"Avg latency {avg_latency} ms"
    )
    print(f"Saved detailed report to {RESULTS_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
