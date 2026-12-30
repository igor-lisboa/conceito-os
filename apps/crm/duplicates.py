"""Leads that look like the one being added (CRM-011): same email, profile or website in the contact field.

Only a warning. Two people of one company can be two leads, so the person decides.
"""

import re

from .models import Lead

# Addresses that many people share, so they say nothing about being the same lead.
SHARED_DOMAINS = {
    "gmail.com", "hotmail.com", "outlook.com", "outlook.com.br", "live.com", "yahoo.com", "yahoo.com.br", "icloud.com",
    "uol.com.br", "bol.com.br", "terra.com.br", "instagram.com", "tiktok.com", "facebook.com", "linkedin.com",
    "youtube.com", "twitter.com", "x.com", "wa.me", "linktr.ee",
}
_EMAIL = re.compile(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)")
_PROFILE = re.compile(r"(?:instagram\.com|tiktok\.com|twitter\.com|x\.com)/@?([\w.]+)")
_HANDLE = re.compile(r"(?<![\w.])@([\w.]+)")
_DOMAIN = re.compile(r"(?<![\w@.-])(?:https?://)?(?:www\.)?([a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,})")


def marks_of(contact):
    """"Ana, ana@loja.com.br, @loja" -> {"email:ana@loja.com.br", "domain:loja.com.br", "handle:loja"}"""
    text = (contact or "").lower()
    marks = {f"email:{match[0].rstrip('.')}" for match in _EMAIL.finditer(text)}
    domains = {match[1] for match in _EMAIL.finditer(text)}
    text = _EMAIL.sub(" ", text)
    marks |= {f"handle:{name.rstrip('.')}" for name in _PROFILE.findall(text) + _HANDLE.findall(text)}
    domains |= set(_DOMAIN.findall(_HANDLE.sub(" ", _PROFILE.sub(" ", text))))
    return marks | {f"domain:{domain}" for domain in domains if domain not in SHARED_DOMAINS}


def leads_like(organization, contact):
    marks = marks_of(contact)
    if not marks:
        return []
    others = Lead.objects.filter(organization=organization, anonymized_at__isnull=True).exclude(contact="")
    return [lead for lead in others if marks & marks_of(lead.contact)]
