import re
from typing import List, Optional, Set


# Indian phone patterns
INDIAN_MOBILE_RE = re.compile(r'(?<!\d)([6-9]\d{9})(?!\d)')
INDIAN_WITH_PREFIX_RE = re.compile(r'(?:\+?91[\s\-]?)?(\d{10})')
INDIAN_MAPS_FORMAT_RE = re.compile(r'(\d{5})\s(\d{5})')
GENERIC_PHONE_RE = re.compile(r'(?:\+?91[\s\-]?)?(?:0?\d{2,4}[\s\-]?)?\d{5}[\s\-]?\d{5}')

FALSE_POSITIVE_PATTERNS = [
    re.compile(r'20[0-2]\d{8}'),
    re.compile(r'^\d{4}[-/]\d{2}'),
]


def is_valid_mobile(number: str) -> bool:
    """Check if a 10-digit string is a valid Indian mobile number."""
    if len(number) != 10 or number[0] not in '6789':
        return False
    # Filter repeated digits (e.g. 9999999999, 8888888888)
    if len(set(number)) <= 2:
        return False
    # Filter repeated patterns (e.g. 7011070110)
    if number[:5] == number[5:]:
        return False
    # Filter sequential (e.g. 6789012345)
    if all(int(number[i+1]) - int(number[i]) == 1 for i in range(9)):
        return False
    # Filter obvious non-phone
    for pat in FALSE_POSITIVE_PATTERNS:
        if pat.match(number):
            return False
    return True


def normalize_phone(raw: str) -> Optional[str]:
    """Extract and normalize an Indian phone number to 10 digits."""
    digits = re.sub(r'[^\d]', '', raw)
    if digits.startswith('91') and len(digits) == 12:
        digits = digits[2:]
    elif digits.startswith('0') and len(digits) == 11:
        digits = digits[1:]
    if len(digits) == 10 and is_valid_mobile(digits):
        return digits
    return None


def extract_phones_from_text(text: str) -> List[str]:
    """Extract all valid Indian phone numbers from text."""
    found: Set[str] = set()
    
    for match in INDIAN_MAPS_FORMAT_RE.finditer(text):
        candidate = match.group(1) + match.group(2)
        if candidate.startswith('0') and len(candidate) == 11:
            candidate = candidate[1:]
        if is_valid_mobile(candidate):
            found.add(candidate)
    
    for match in INDIAN_MOBILE_RE.finditer(text):
        if is_valid_mobile(match.group(1)):
            found.add(match.group(1))
    
    for match in INDIAN_WITH_PREFIX_RE.finditer(text):
        num = match.group(1)
        if is_valid_mobile(num):
            found.add(num)
    
    for match in GENERIC_PHONE_RE.finditer(text):
        digits = re.sub(r'[^\d]', '', match.group(0))
        if digits.startswith('91') and len(digits) == 12:
            digits = digits[2:]
        if len(digits) == 10 and is_valid_mobile(digits):
            found.add(digits)
    
    return sorted(found)


def extract_phones_from_tel_links(html: str) -> List[str]:
    """Extract phone numbers from href="tel:..." links."""
    found: Set[str] = set()
    for match in re.finditer(r'href="tel:([^"]+)"', html):
        digits = re.sub(r'[^\d]', '', match.group(1))
        if digits.startswith('91') and len(digits) == 12:
            digits = digits[2:]
        if len(digits) == 10 and is_valid_mobile(digits):
            found.add(digits)
    return sorted(found)


def extract_phones_from_json(text: str) -> List[str]:
    """Extract phone numbers from JSON/script content."""
    found: Set[str] = set()
    for match in re.finditer(r'"(?:telephone|phone|mobile|contact)["\s:]+["\']?(\+?91?[\s\-]?\d{5}[\s\-]?\d{5})', text, re.I):
        digits = re.sub(r'[^\d]', '', match.group(1))
        if digits.startswith('91') and len(digits) == 12:
            digits = digits[2:]
        if len(digits) == 10 and is_valid_mobile(digits):
            found.add(digits)
    return sorted(found)


def extract_all_phones(text: str, html: str = "") -> List[str]:
    """Extract all phone numbers from text and optional HTML."""
    phones = set()
    phones.update(extract_phones_from_text(text))
    if html:
        phones.update(extract_phones_from_tel_links(html))
        phones.update(extract_phones_from_json(html))
    return sorted(phones)
