import re
from datetime import datetime, timezone, timedelta
from database import db


def get_current_bulgarian_time() -> datetime:
    """Returns current Bulgarian local time (UTC+2) as naive datetime for accurate comparisons."""
    return datetime.now(timezone.utc).astimezone(timezone(timedelta(hours=2))).replace(tzinfo=None)


def resolve_embed_url(video_identifier: str) -> str:
    """
    Resolves video identifier or URL to a playable iframe embed URL.
    Supports Google Drive, Abyss.to / Hydrax, and Streamtape.
    """
    if not video_identifier:
        return None
    val = video_identifier.strip()

    # 1. Google Drive (gdrive:ID or drive:ID)
    if val.startswith('gdrive:') or val.startswith('drive:'):
        clean_id = val.split(':', 1)[1].strip()
        return f"https://drive.google.com/file/d/{clean_id}/preview"

    # 2. Abyss.to / Hydrax
    if val.startswith('abyss:') or val.startswith('hydrax:'):
        clean_id = val.split(':', 1)[1].strip()
        return f"https://playhydrax.com/?v={clean_id}"

    if val.startswith('http://') or val.startswith('https://'):
        # Google Drive full URLs
        if 'drive.google.com' in val or 'docs.google.com' in val:
            m_file = re.search(r'/file/d/([a-zA-Z0-9_\-]+)', val)
            if m_file:
                return f"https://drive.google.com/file/d/{m_file.group(1)}/preview"
            m_id = re.search(r'[?&]id=([a-zA-Z0-9_\-]+)', val)
            if m_id:
                return f"https://drive.google.com/file/d/{m_id.group(1)}/preview"
            tokens = re.findall(r'[a-zA-Z0-9_\-]{20,}', val)
            if tokens:
                return f"https://drive.google.com/file/d/{tokens[0]}/preview"
            return val

        if 'abyss.to' in val or 'abysscdn.com' in val or 'hydrax' in val:
            m_v = re.search(r'[?&]v=([a-zA-Z0-9_\-]+)', val)
            if m_v:
                return f"https://playhydrax.com/?v={m_v.group(1)}"
            m1 = re.search(r'(?:abyss\.to|hydrax\.net)/(?:embed|v|watch)/([a-zA-Z0-9_\-]+)', val)
            if m1:
                return f"https://playhydrax.com/?v={m1.group(1)}"
            parts = val.split('?')[0].rstrip('/').split('/')
            return f"https://playhydrax.com/?v={parts[-1]}"

        if 'anonmp4.' in val:
            # Normalize all AnonMP4 domains (anonmp4.to, anonmp4.art, anonmp4.xyz, etc.) to canonical embed domain anonmp4.help
            val = re.sub(r'anonmp4\.(?:to|com|net|xyz|xyzapi|art)', 'anonmp4.help', val)
            if '/v/' in val:
                return val.replace('/v/', '/embed/')
            if '/embed/' in val:
                return val
            parts = val.split('?')[0].rstrip('/').split('/')
            return f"https://anonmp4.help/embed/{parts[-1]}"
        if 'streamtape.com/v/' in val:
            return val.replace('streamtape.com/v/', 'streamtape.com/e/')

        # YouTube (watch, shorts, youtu.be)
        yt_match = re.search(r'(?:youtube\.com/(?:watch\?v=|shorts/|embed/)|youtu\.be/)([a-zA-Z0-9_\-]{11})', val)
        if yt_match:
            return f"https://www.youtube.com/embed/{yt_match.group(1)}"

        # Vimeo
        vimeo_match = re.search(r'vimeo\.com/(?:video/)?(\d+)', val)
        if vimeo_match and 'player.vimeo.com' not in val:
            return f"https://player.vimeo.com/video/{vimeo_match.group(1)}"

        # Dailymotion
        dm_match = re.search(r'(?:dailymotion\.com/video/|dai\.ly/)([a-zA-Z0-9]+)', val)
        if dm_match:
            return f"https://www.dailymotion.com/embed/video/{dm_match.group(1)}"

        # OK.ru
        ok_match = re.search(r'ok\.ru/video/(\d+)', val)
        if ok_match:
            return f"https://ok.ru/videoembed/{ok_match.group(1)}"

        # Any other HTTP/HTTPS embed or video URL
        return val

    # 3. AnonMP4 (legacy fallback)
    if val.startswith('anon:') or val.startswith('anonmp4:'):
        clean_id = val.split(':', 1)[1].strip()
        return f"https://anonmp4.help/embed/{clean_id}"

    if 'anon' in val.lower():
        clean_id = val.replace('anon:', '').replace('anonmp4:', '').strip()
        return f"https://anonmp4.help/embed/{clean_id}"

    # 4. Streamtape
    return f"https://streamtape.com/e/{val}/"


def get_server_name(video_identifier: str) -> str:
    """Returns human-readable name of the streaming server."""
    if not video_identifier:
        return "Cloud Stream"
    val = video_identifier.strip().lower()
    if 'gdrive' in val or 'drive.google' in val or 'docs.google' in val or val.startswith('drive:'):
        return "Google Drive"
    if 'abyss' in val or 'hydrax' in val:
        return "Abyss / Hydrax Cloud"
    if 'anon' in val:
        return "AnonMP4 Cloud"
    if 'streamtape' in val or 'streamta.pe' in val:
        return "Streamtape Cloud"
    if 'catbox.moe' in val:
        return "Catbox Cloud"
    if val.startswith('http://') or val.startswith('https://'):
        m = re.search(r'https?://(?:www\.)?([^/]+)', val)
        if m:
            return m.group(1).capitalize()
        return "External Stream"
    return "Streamtape Cloud"


class MediaItem(db.Model):
    """
    Represents a movie or a TV series in the catalog.
    For movies: streamtape_id stores the direct video identifier (Streamtape or AnonMP4).
    For series: episodes relationship stores individual season/episode streamtape_ids.
    """
    __tablename__ = 'media_items'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    release_year = db.Column(db.Integer, nullable=True, index=True)
    genre = db.Column(db.String(150), nullable=True, index=True)
    rating = db.Column(db.Float, nullable=True, default=7.0)
    poster_url = db.Column(db.String(500), nullable=True)
    backdrop_url = db.Column(db.String(500), nullable=True)  # Wide 16:9 banner image for Hero section
    is_featured = db.Column(db.Boolean, default=False, index=True)  # Pinned to Hero Banner
    media_type = db.Column(db.String(20), nullable=False, default='movie', index=True)  # 'movie' or 'series'
    streamtape_id = db.Column(db.Text, nullable=True)  # Video ID or full embed URL
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    # Relationship to episodes (only applicable when media_type == 'series')
    episodes = db.relationship(
        'Episode',
        backref='media_item',
        cascade='all, delete-orphan',
        lazy=True,
        order_by='Episode.season_num, Episode.episode_num'
    )

    @property
    def embed_url(self):
        """Returns the iframe embed URL for movies (Streamtape or AnonMP4)."""
        return resolve_embed_url(self.streamtape_id)

    @property
    def server_name(self):
        return get_server_name(self.streamtape_id)

    @property
    def safe_poster_url(self):
        """Returns the poster URL or a default placeholder."""
        if self.poster_url and self.poster_url.strip():
            return self.poster_url.strip()
        return "https://images.unsplash.com/photo-1489599849927-2ee91cede3ba?auto=format&fit=crop&w=600&q=80"

    @property
    def safe_backdrop_url(self):
        """
        Returns the wide horizontal 16:9 banner URL for Hero section.
        Falls back to poster_url or a cinema wallpaper.
        """
        if self.backdrop_url and self.backdrop_url.strip():
            return self.backdrop_url.strip()
        if self.poster_url and self.poster_url.strip():
            return self.poster_url.strip()
        return "https://images.unsplash.com/photo-1536440136628-849c177e76a1?auto=format&fit=crop&w=1920&q=80"

    @property
    def genres_list(self):
        """Returns clean list of genre strings."""
        if not self.genre:
            return []
        return [g.strip() for g in self.genre.split(',') if g.strip()]

    @property
    def seasons_dict(self):
        """
        Groups episodes by season number in sorted order.
        Returns: {1: [Episode1, Episode2], 2: [...]}
        """
        seasons = {}
        for ep in self.episodes:
            seasons.setdefault(ep.season_num, []).append(ep)
        return dict(sorted(seasons.items()))

    @property
    def episode_count(self):
        return len(self.episodes)

    @property
    def formatted_rating(self):
        if self.rating is not None:
            return f"{self.rating:.1f}"
        return "N/A"

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'description': self.description,
            'release_year': self.release_year,
            'genre': self.genre,
            'rating': self.rating,
            'poster_url': self.safe_poster_url,
            'media_type': self.media_type,
            'streamtape_id': self.streamtape_id,
            'embed_url': self.embed_url,
            'episode_count': self.episode_count,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if self.created_at else None
        }

    def __repr__(self):
        return f"<MediaItem {self.id}: {self.title} ({self.media_type})>"


class Episode(db.Model):
    """
    Represents an episode of a TV series with its own Streamtape/Hydrax/GDrive Video ID.
    Supports scheduled publishing, custom locking, and coming soon announcements.
    """
    __tablename__ = 'episodes'

    id = db.Column(db.Integer, primary_key=True)
    media_id = db.Column(db.Integer, db.ForeignKey('media_items.id', ondelete='CASCADE'), nullable=False, index=True)
    season_num = db.Column(db.Integer, nullable=False, default=1)
    episode_num = db.Column(db.Integer, nullable=False, default=1)
    title = db.Column(db.String(255), nullable=True)
    streamtape_id = db.Column(db.Text, nullable=False)
    is_locked = db.Column(db.Boolean, default=False, nullable=False, index=True)
    release_date = db.Column(db.DateTime, nullable=True, index=True)
    custom_message = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def is_currently_locked(self):
        """
        Returns True if episode is locked for normal visitors.
        Rule:
        1. If release_date is set in the future (compared to Bulgarian time) -> ALWAYS LOCKED!
        2. If release_date is in the past -> UNLOCKED (premiere has arrived).
        3. If no release_date is set -> governed by manual is_locked flag.
        """
        rel_date = getattr(self, 'release_date', None)
        if rel_date:
            curr_bg = get_current_bulgarian_time()
            if curr_bg < rel_date:
                return True
            else:
                return False

        return bool(getattr(self, 'is_locked', False))

    @property
    def formatted_release_date(self):
        """Returns release date formatted in Bulgarian (DD.MM.YYYY г., HH:MM ч.)."""
        rel_date = getattr(self, 'release_date', None)
        if not rel_date:
            return None
        try:
            return rel_date.strftime("%d.%m.%Y г., %H:%M ч.")
        except Exception:
            return str(rel_date)

    @property
    def release_date_iso(self):
        """Returns ISO string for JavaScript countdown timer."""
        rel_date = getattr(self, 'release_date', None)
        if not rel_date:
            return None
        try:
            return rel_date.strftime("%Y-%m-%dT%H:%M:%S")
        except Exception:
            return None

    @property
    def embed_url(self):
        """Returns the iframe embed URL for episode."""
        return resolve_embed_url(self.streamtape_id)

    @property
    def server_name(self):
        return get_server_name(self.streamtape_id)

    @property
    def display_code(self):
        return f"S{self.season_num:02d}E{self.episode_num:02d}"

    @property
    def display_title(self):
        if self.title and self.title.strip():
            return f"{self.display_code}: {self.title.strip()}"
        return f"{self.display_code} - Епизод {self.episode_num}"

    def to_dict(self):
        return {
            'id': self.id,
            'media_id': self.media_id,
            'season_num': self.season_num,
            'episode_num': self.episode_num,
            'title': self.title,
            'display_code': self.display_code,
            'display_title': self.display_title,
            'streamtape_id': self.streamtape_id,
            'embed_url': self.embed_url,
            'is_locked': getattr(self, 'is_locked', False),
            'is_currently_locked': self.is_currently_locked,
            'release_date': self.formatted_release_date,
            'release_date_iso': self.release_date_iso,
            'custom_message': getattr(self, 'custom_message', None),
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M') if getattr(self, 'created_at', None) else None
        }

    def __repr__(self):
        return f"<Episode {self.id}: Media={self.media_id} {self.display_code}>"


class SiteSetting(db.Model):
    """
    Stores key-value system settings such as maintenance lock and custom alerts.
    """
    __tablename__ = 'site_settings'

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=True)

    @classmethod
    def get(cls, key: str, default: str = None) -> str:
        try:
            item = cls.query.filter_by(key=key).first()
            return item.value if item and item.value is not None else default
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
            return default

    @classmethod
    def set(cls, key: str, value: str) -> None:
        try:
            item = cls.query.filter_by(key=key).first()
            if not item:
                item = cls(key=key, value=value)
                db.session.add(item)
            else:
                item.value = value
            db.session.commit()
        except Exception as e:
            try:
                db.session.rollback()
            except Exception:
                pass
            raise e

