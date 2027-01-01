class Catalog:
    """Knows which titles the library owns and how many copies of each."""

    def __init__(self):
        self.copies = {}

    def add(self, title, copies=1):
        """Add copies of a title. Adding a title again increases its copies."""
        self.copies[title] = self.copies.get(title, 0) + copies

    def count(self, title):
        """How many copies the library owns. 0 if the title is unknown."""
        return self.copies.get(title, 0)

    def search(self, text):
        """Titles that contain the text, from A to Z. Capital letters do not matter."""
        return sorted(title for title in self.copies if text.lower() in title.lower())
