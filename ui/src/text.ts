/**
 * Small text clean-ups for showing LLM output on screen.
 *
 * Answers (and the claim-check statements quoted from them) often contain narrow
 * no-break spaces (U+202F) and other no-break spaces between words. Browsers draw
 * U+202F so thin that words appear glued together ("AdobeInc."), so the UI shows
 * them as normal spaces. Only the display changes; the API response is untouched.
 */

/** Replace no-break and narrow no-break spaces with normal spaces. */
export function tidySpaces(text: string): string {
  return text.replace(/[   ]/g, ' ')
}
