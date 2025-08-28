_BOOK_KEYWORDS = {
    "book","books","novel","novels","author","authors","genre","genres",
    "read","reading","recommend","recommendation","series","literature",
    "story","stories","tale","plot","chapter","chapters",
    "fantasy","romance","sci-fi","science fiction","mystery","thriller",
    "dystopia","classic","young adult","ya","memoir","nonfiction","non-fiction",
    "biography","autobiography","historical","history","adventure","drama",
    "poetry","horror","crime","detective","suspense","mythology","folklore",
    "fairy tale","fairy tales","fable","legend","epic",
    "audiobook","audiobooks","ebook","e-book","paperback","hardcover",
    "manga","comic","comics","graphic novel","graphic novels",
    "steampunk","cyberpunk","space opera","urban fantasy","magical realism",
    "gothic","noir","paranormal","supernatural","apocalyptic","post-apocalyptic",
    "slice of life","rom-com","coming of age","children’s","kids","middle grade",
    "library","librarian","bestseller","prize","award","review","reviews",
    "recommend me","suggest me","goodreads"
}

def is_on_topic(text: str) -> bool:
    t = (text or "").lower()
    if any(k in t for k in _BOOK_KEYWORDS):
        return True
    if any(k in t for k in ["another","more like","similar","same vibe","next one","continue"]):
        return True
    return False
