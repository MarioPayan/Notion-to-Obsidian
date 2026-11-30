# Language of the text the vault adds to notes (banners, labels, the status
# index): "en" or "es", passed by render.sh as `jq --arg lang`.
# Used as a module (`include "lang";`, run jq with -L lib/jq).

def lang: $ARGS.named.lang // "en";

# tr(ENGLISH; SPANISH): the text for the configured language.
def tr($en; $es): if lang == "es" then $es else $en end;
