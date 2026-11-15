TEMPLATES = [
    {
        "id": "cover-story",
        "name": "Cover story",
        "description": "Print and the newsletter carry the full body. Social cards lead with the headline.",
    },
    {
        "id": "news-brief",
        "name": "News brief",
        "description": "Print keeps the full body. The newsletter stops after two paragraphs. Social cards lead with the deck.",
    },
    {
        "id": "interview",
        "name": "Interview",
        "description": "Print keeps the full body. The newsletter and the cards lead with the pull quote, and questions keep their labels.",
    },
]

TEMPLATE_IDS = {item["id"] for item in TEMPLATES}
CHANNEL_IDS = ["print", "newsletter", "instagram", "linkedin", "x"]
REQUIRED_CHANNELS = set(CHANNEL_IDS)
