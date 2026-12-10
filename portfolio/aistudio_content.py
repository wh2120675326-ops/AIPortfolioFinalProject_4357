"""Read-only presentation content: original documents, finished media, creator-confirmed roles.

Original prompt text is transcribed from AIStudio/Example 1.docx. The separate
reconstructed example is deliberately not presented as a historical prompt.
"""

PROJECT = {
    "summary": "The Fifth Signal: a team sci-fi film concept presented through AI-generated posters, character visuals, and a finished trailer.",
    "description": "A media creation case study for the Google AI Studio Media Project. Explore the finished campaign, a documented poster revision, and my main contribution: generating most of the video material.",
    "business_problem": "A film concept needs a clear story, recognizable characters, and a consistent visual direction before an audience can respond to it. This project uses a poster campaign and trailer to communicate a sci-fi thriller concept. Its business application is creative pitching and early marketing visualization, rather than a deployed media-generation application.",
    "tools_used": "TapNow — primary video-generation tool\nCapCut — additional video generation\nDoubao — additional video generation\nChatGPT — posters and story outline\nJianying — video editing within the team",
    "key_features": "Three distinct movie posters sharing one story and visual direction.\nFour character visuals: Alex, Ryan, Maya, and Ethan.\nA complete trailer with its original soundtrack.\nA documented before-and-after poster prompt revision.\nAn image gallery and preserved original project materials.",
    "role": "My main contribution was generating most of the video material. I also suggested revisions to the edit; I was not responsible for the main editing work. The finished campaign was a team project.",
    "challenges": "The documented poster review identified characters that occupied too much of the composition, a setting that lacked prominence, and a need for a more photographic style. The revised prompt addressed composition, character identity, visual realism, and unwanted elements. Consistent characters and visual direction were also central goals of the project brief.",
    "lessons_learned": "Specific composition instructions make visual priorities clearer than a generic style request. Character references need explicit consistency constraints. Video material needs to support the shared story and final edit, rather than work only as isolated attractive clips.",
    "image": "images/projects/aistudio/hero-poster.png",
    "image_alt": "The Fifth Signal hero poster: four characters beneath Waco's ALICO building, with a dark sky and red lighting.",
    "links": [],
    "is_placeholder": False,
}

IMAGE_ROOT = "images/projects/aistudio/"
POSTERS = [
    {"title": "The Hero Poster", "file": IMAGE_ROOT + "hero-poster.png",
     "alt": "Four characters in the lower part of a vertical Fifth Signal poster; the ALICO building rises above them.",
     "caption": "Character identity, grounded in the scale of the ALICO building. This is also the revised result in the documented prompt case."},
    {"title": "The World Poster", "file": IMAGE_ROOT + "world-poster.png",
     "alt": "The ALICO building above an underground facility with drones, robots, four small figures, and red machine eyes.",
     "caption": "A larger view of the movie's threat: a building, a hidden facility, and an AI-controlled environment."},
    {"title": "The Mystery Poster", "file": IMAGE_ROOT + "mystery-poster.png",
     "alt": "Four figures face a glass-walled facility, with a larger shadowy figure visible beyond the glass.",
     "caption": "Reflections and silhouettes turn the story's uncertainty about identity into a visual question."},
]
CHARACTERS = [
    {"title": "Alex", "role": "The Engineer", "file": IMAGE_ROOT + "alex.jpg",
     "alt": "Alex's character visual, seated beside screens in a futuristic control room.",
     "description": "The technical specialist who investigates the AI system and the experiment's purpose."},
    {"title": "Ryan", "role": "The Fighter", "file": IMAGE_ROOT + "ryan.jpg",
     "alt": "Ryan's character visual in tactical clothing inside a dark facility.",
     "description": "The physical protector whose impulsiveness adds pressure as the group becomes suspicious."},
    {"title": "Maya", "role": "The Unknown", "file": IMAGE_ROOT + "maya.jpg",
     "alt": "Maya's character visual beside a reflective glass surface and illuminated technical screens.",
     "description": "The character associated with memory gaps and uncertainty about identity."},
    {"title": "Ethan", "role": "The Leader", "file": IMAGE_ROOT + "ethan.jpg",
     "alt": "Ethan's character visual in tactical clothing with blue-lit screens in the background.",
     "description": "The group leader who tries to keep everyone together during the lockdown."},
]

ORIGINAL_PROMPT = "Create a movie poster for The Fifth Signal using the four provided character reference images and the two provided images of the building where the story takes place. Keep the characters’ facial features consistent with the reference images and do not distort their faces. The characters do not need to hold large guns. Create a cinematic sci-fi movie poster."
REVISED_PROMPT = """Create a vertical theatrical movie poster for The Fifth Signal using the four provided character reference images and the provided images of the real building.

Preserve the identity and facial features of all four characters. Do not distort or significantly change their faces.

Make the characters smaller in the overall composition so the building and environment have more visual importance. Use the building as a major part of the background and create a stronger sense of scale.

Use an ultra-realistic cinematic portrait photography style with realistic camera quality, natural facial details, dramatic lighting, realistic depth, and a dark sci-fi atmosphere.

Do not give the characters large guns. Avoid distorted faces, oversized characters, cartoon styling, and unnecessary visual clutter."""
PROMPT_CHANGES = [
    {"title": "Composition and scale", "text": "The revised prompt explicitly makes the characters smaller and gives the building more visual importance. The resulting vertical layout reserves more space for the setting."},
    {"title": "A photographic direction", "text": "The revision specifies cinematic portrait photography, natural facial details, realistic depth, and dramatic lighting. These are creative directions; they do not prove that a real camera was used."},
    {"title": "Character consistency", "text": "Both prompts use reference images. The revision strengthens the instruction to preserve all four characters' identities and facial features."},
    {"title": "Clear constraints", "text": "The revision names unwanted results: large guns, oversized characters, distorted faces, cartoon styling, and visual clutter."},
]
RECONSTRUCTED_PROMPT = "Create a cinematic establishing shot of the ALICO building in Waco at night. Keep the building recognizable beneath a dark, clouded sky. Use cold blue ambient light, restrained red accents, low-key lighting, and a tense science-fiction thriller atmosphere. Use a slow, deliberate camera movement to introduce the setting. Avoid unrelated text, logos, or extra buildings that distract from the main location."

PROCESS = [
    {"title": "Define the story", "text": "The project brief establishes a near-future experiment beneath Waco's ALICO building: four students enter, but five consciousness signals appear."},
    {"title": "Develop the visual identity", "text": "Four character visuals and three poster directions explore the same setting, cast, and dark sci-fi atmosphere."},
    {"title": "Refine the poster prompt", "text": "The documented comparison identifies composition and style problems, then shows a more specific prompt and its revised result."},
    {"title": "Generate the video material", "text": "I generated most of the video material. TapNow was the main video-generation tool; CapCut and Doubao were also used for video generation in the project."},
    {"title": "Assemble and review", "text": "The team used Jianying for editing. I contributed suggestions for revisions rather than leading the main edit. The complete trailer below preserves the finished picture and sound."},
]


def page_context():
    return {
        "studio_posters": POSTERS, "studio_characters": CHARACTERS,
        "studio_original_prompt": ORIGINAL_PROMPT, "studio_revised_prompt": REVISED_PROMPT,
        "studio_prompt_changes": PROMPT_CHANGES, "studio_reconstructed_prompt": RECONSTRUCTED_PROMPT,
        "studio_process": PROCESS,
    }
