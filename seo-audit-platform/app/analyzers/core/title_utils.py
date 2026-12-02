import re


class TitleUtils:

    SEPARATORS = ["|", "-", ":", "•"]

    @staticmethod
    def estimate_pixel_width(title: str) -> int:
        """
        Approximate Google SERP pixel width.

        Uppercase ≈ 11 px
        Lowercase ≈ 8 px
        Space ≈ 4 px
        """

        width = 0

        for c in title:

            if c == " ":
                width += 4

            elif c.isupper():
                width += 11

            else:
                width += 8

        return width

    @staticmethod
    def words(title: str):

        return re.findall(r"\w+", title.lower())

    @staticmethod
    def has_separator(title: str):

        return any(
            sep in title
            for sep in TitleUtils.SEPARATORS
        )

    @staticmethod
    def duplicate_ratio(words):

        if not words:
            return 0

        return 1 - (
            len(set(words))
            /
            len(words)
        )