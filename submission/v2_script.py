"""Legend Blindness v2 script. Lines are the voice-over exactly as specified; on-screen text lives in build_v2.py."""
ACTS = {
    "a1": ["Imagine asking AI which city lost the most people. The numbers stay the same. The question stays the same. All we do is swap the bars. Should that change the answer?",
           "When AI reads charts, a simple formatting change can change the conclusion someone acts on."],
    "a2": ["We started with real Census population data. Our first test scored 100 percent. Then we spotted a flaw in our own experiment: 2022 was always on the left. Gemini could get the answer right without using the legend.",
           "So we shuffled the year order across cases, and kept it the same within each case's colour versions."],
    "a3": ["Which city lost the most people? The verified answer is Florence. With 2023 on the left, Gemini answered Millbrae, three times. We swapped the bars, keeping the data, colours and question the same. Gemini answered Florence, three times."],
    "a4": ["That gave us the idea for Legend Blindness: a repeatable way to test whether AI gives the same answer when the data stays fixed and the chart's appearance changes.",
           "Anyone can rerun the whole pipeline with one command, even without an API key."],
    "a5": ["Across 60 paired cases and 240 chart variants, accuracy fell from 71.7 to 58.3 percent as the colours got closer. Eight of 43 correct answers flipped to wrong, and none flipped the other way.",
           "Then we tested 10 hand-verified cases in both orders, each run three times. With 2022 on the left, all 10 were correct. With 2023 on the left, only 3 were correct with clear colours, and none with close colours. All three repeats agreed every time.",
           "This is what we measured on the Gemini model we tested.",
           "And a pixel check proves the variants differ only in colour, nothing else."],
    "a6": ["If an AI reads a chart, swap the series order. If the answer changes, check the source data."],
}
