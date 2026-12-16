type ArtworkKind = 'movie' | 'series' | 'collection' | 'episode';

export function artworkUrl(kind: ArtworkKind, id: number, field: 'poster' | 'fanart' | 'thumb', source?: string | null) {
  if (!source?.trim()) return '';
  // Kodi can replace an image with a different URL under the same media ID.
  // Send a version marker without putting the remote address in request logs.
  let version = 2166136261;
  for (let index = 0; index < source.length; index++) {
    version = Math.imul(version ^ source.charCodeAt(index), 16777619);
  }
  return `/api/artwork/${kind}/${id}/${field}?v=${(version >>> 0).toString(36)}`;
}
