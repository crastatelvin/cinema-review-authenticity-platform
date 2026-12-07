"""P1-42: per-class language-ID accuracy over a labeled sample (printed)."""

from collections import Counter, defaultdict

from app.services.normalization import detect_language_v1, normalize_row

LABELED = [
    # en
    ("A tightly wound thriller with superb sound design and restraint", "en"),
    ("The performances carry a familiar story to genuinely moving heights", "en"),
    ("Slow in the middle but the climax repays patience handsomely", "en"),
    ("Easily the most assured direction of the year so far in mainstream cinema", "en"),
    # hi (Devanagari)
    ("यह फिल्म बेहद शानदार है और सब कलाकारों ने अच्छा काम किया है", "hi"),
    ("कहानी धीमी है लेकिन अंत में भावनात्मक चरम बहुत प्रभावी है", "hi"),
    ("निर्देशन मजबूत है और संगीत फिल्म को ऊंचाई तक ले जाता है", "hi"),
    # hinglish (Roman Hindi dominant)
    ("Yaar movie ekdum bakwas hai, paisa vasool bilkul nahi hua mera", "hinglish"),
    ("Full paisa vasool picture bhai, maza aa gaya ekdum hall mein", "hinglish"),
    ("Interval tak mast hai film, climax bhi kamaal ka hai suna hai", "hinglish"),
    # mixed (balanced code-switch / multi-script)
    ("The first half was slow but the interval block ka scene toh kamaal tha, absolutely goosebumps guaranteed moment for the crowd", "mixed"),
    ("Movie bahut hi शानदार थी yaar, interval block was too good honestly", "hinglish"),
    # mr
    ("हा चित्रपट खूप छान आहे आणि सर्वांनी चांगले काम केले आहे", "mr"),
    ("कथा हळूहळू उलगडते आणि शेवट अतिशय भावनिक आहे खरोखर सांगायचे तर", "mr"),
    # ta / te / bn
    ("இது ஒரு சிறந்த திரைப்படம், நடிப்பு மிகவும் அருமையாக இருந்தது", "ta"),
    ("ఇది చాలా మంచి సినిమా, నటన అద్భుతంగా ఉంది నిజంగా చెప్పాలంటే", "te"),
    ("এটি একটি চমৎকার চলচ্চিত্র, অভিনয় ছিল সত্যিই অসাধারণ এবং মন ছুঁয়ে গেছে", "bn"),
    ("கதை மெதுவாக நகர்ந்தாலும் இறுதி காட்சி மனதை தொட்டது உண்மையாகவே", "ta"),
]


def test_per_class_accuracy_reported():
    correct: Counter = Counter()
    totals: Counter = Counter()
    misses = []
    for text, expected in LABELED:
        predicted = detect_language_v1(text)
        totals[expected] += 1
        if predicted == expected:
            correct[expected] += 1
        else:
            misses.append((expected, predicted, text[:40]))

    per_class = {
        label: round(correct[label] / totals[label], 3) for label in sorted(totals)
    }
    overall = round(sum(correct.values()) / sum(totals.values()), 3)
    print(f"\nLanguage-ID accuracy overall={overall} per-class={per_class} misses={misses}")

    assert overall >= 0.85, f"overall accuracy {overall} (misses: {misses})"
    for label, accuracy in per_class.items():
        if totals[label] >= 2:
            assert accuracy >= 0.75, f"class {label} accuracy {accuracy}: {misses}"
    # The two headline classes for this product must be solid.
    assert per_class["hi"] == 1.0
    assert per_class["hinglish"] == 1.0


def test_mixed_class_via_normalize_row():
    row = normalize_row(
        {
            "platform": "tmdb",
            "text": "The first half was slow but the interval block ka scene toh kamaal tha, absolutely goosebumps guaranteed moment for the crowd",
            "author": "x",
            "source_url": "https://example.com/1",
        }
    )
    assert row["language"] == "mixed"
