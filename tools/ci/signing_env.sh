#!/bin/sh
# Resolve the iOS signing and upload secrets from whichever name the account used.
#
# Why this exists: a GitHub secret is addressable only by the exact name a
# `${{ secrets.NAME }}` reference asks for. If the secret was created under a
# different spelling, the reference yields an empty string, and the step that
# needs it fails naming the *workflow's* spelling - never the one that exists.
# The value is present and correct and the build still cannot find it, with
# nothing in the log to say so.
#
# The same values are spelled differently by different Apple/GitHub templates:
#
#   .p12 certificate   IOS_DISTRIBUTION_P12_BASE64
#                      IOS_DISTRIBUTION_CERTIFICATE_BASE64
#                      IOS_CERTIFICATE_BASE64
#   .p12 password      IOS_DISTRIBUTION_P12_PASSWORD
#                      IOS_CERTIFICATE_PASSWORD
#   profile            IOS_APP_STORE_PROFILE_BASE64
#                      IOS_PROVISIONING_PROFILE_BASE64
#   API key            ASC_PRIVATE_KEY_BASE64   (the name this repo uses)
#                      ASC_KEY_BASE64
#
# The workflow passes every spelling into the job as a SECRET_* variable; this
# file picks whichever is set, normalises it, and reports the source **by name**.
# It never prints a value.
#
# Sourced, never executed:
#
#   . tools/ci/signing_env.sh
#   signing_env_resolve          # export the canonical names; non-zero on bad data
#   signing_env_missing          # the canonical names still unset, with spellings
#
# Canonical names after resolve: P12_BASE64, P12_PASSWORD, PROFILE_BASE64,
# ASC_KEY_ID, ASC_ISSUER_ID, ASC_KEY_BASE64.

# A UTF-8 BOM is three bytes, not text. Built with printf so no `case` or
# expansion below depends on the shell's idea of an escape sequence.
_SIGNING_ENV_BOM=$(printf '\357\273\277')

signing_env_get() {
    # Print the value of the environment variable named by $1; empty if unset.
    # Deliberately not via `printenv`: that adds/exits on a newline. And not via
    # an unquoted expansion: that would glob. eval is the only POSIX route to an
    # indirect read; $1 is always a name from signing_env_candidates below, never
    # user input, and is checked to be a plain identifier first.
    case $1 in
        ''|*[!A-Za-z0-9_]*) return 1 ;;
    esac
    eval "printf '%s' \"\${$1-}\""
}

signing_env_trim() {
    # Remove every CR/LF, then leading and trailing spaces and tabs. Base64 from
    # macOS `base64` (wraps at 76 columns), from PowerShell, and from a Windows
    # editor all carry different whitespace; none of it is part of the value.
    printf '%s' "$1" | tr -d '\r\n' | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//'
}

signing_env_clean() {
    _cleaned=$1
    _cleaned=${_cleaned#"$_SIGNING_ENV_BOM"}
    signing_env_trim "$_cleaned"
}

signing_env_candidates() {
    # Candidate SECRET_* variable names for a canonical name, preferred first.
    case $1 in
        P12_BASE64)
            printf '%s\n' SECRET_IOS_DISTRIBUTION_P12_BASE64 \
                SECRET_IOS_DISTRIBUTION_CERTIFICATE_BASE64 \
                SECRET_IOS_CERTIFICATE_BASE64 ;;
        P12_PASSWORD)
            printf '%s\n' SECRET_IOS_DISTRIBUTION_P12_PASSWORD \
                SECRET_IOS_CERTIFICATE_PASSWORD ;;
        PROFILE_BASE64)
            printf '%s\n' SECRET_IOS_APP_STORE_PROFILE_BASE64 \
                SECRET_IOS_PROVISIONING_PROFILE_BASE64 ;;
        ASC_KEY_ID)
            printf '%s\n' SECRET_ASC_KEY_ID ;;
        ASC_ISSUER_ID)
            printf '%s\n' SECRET_ASC_ISSUER_ID ;;
        ASC_KEY_BASE64)
            printf '%s\n' SECRET_ASC_PRIVATE_KEY_BASE64 \
                SECRET_ASC_KEY_BASE64 ;;
        *)
            return 1 ;;
    esac
}

signing_env_kind() {
    case $1 in
        P12_PASSWORD) printf '%s' password ;;
        ASC_KEY_ID) printf '%s' key_id ;;
        ASC_ISSUER_ID) printf '%s' issuer_id ;;
        *) printf '%s' base64 ;;
    esac
}

signing_env_name() {
    # SECRET_IOS_CERTIFICATE_PASSWORD -> IOS_CERTIFICATE_PASSWORD
    printf '%s' "${1#SECRET_}"
}

signing_env_bad() {
    printf '%s\n' "error: $1 ($(signing_env_name "$2")) $3" >&2
    _SIGNING_ENV_INVALID=1
}

signing_env_check_base64() {
    # $1 canonical, $2 source, $3 value.
    case $3 in
        *[!A-Za-z0-9+/=]*)
            # A raw PEM pasted where base64 belongs produced a 0-byte .p8 and an
            # Xcode "keyPathInvalid" exit 78. base64 of a .p8 uses only the
            # standard alphabet, so any other character proves the mistake.
            signing_env_bad "$1" "$2" "is not base64 (there is a character outside A-Z a-z 0-9 + / =). If you pasted the PEM itself, wrap it: [Convert]::ToBase64String([IO.File]::ReadAllBytes('<file>'))"
            return 1 ;;
    esac
    if [ $(( ${#3} % 4 )) -ne 0 ]; then
        signing_env_bad "$1" "$2" "is ${#3} base64 characters, which is not a multiple of 4, so it is truncated or was edited by hand"
        return 1
    fi
    # Base64 of a PowerShell 5 `Out-File` .txt is well-formed base64 that decodes
    # to UTF-16, so every check above still passes: a UTF-16LE copy of a real .p8
    # encodes to 648 characters, a multiple of 4, and only decodes to mojibake.
    # The byte-order mark gives it away. Only the first two base64 characters are
    # stable - the third depends on the next byte - and they are determined by
    # the first decoded byte:
    #   FF -> "//"  (UTF-16LE BOM; PowerShell 5 `>` and Out-File)
    #   FE -> "/v"  (UTF-16BE BOM)
    #   EF -> "77"  (UTF-8 BOM; PowerShell 7 Out-File)
    # A real .p8 begins '-' and a .mobileprovision begins 0x30, which encode as
    # "LS" and "MI". None of the three marks can occur in a healthy file.
    case $3 in
        //*|/v*)
            signing_env_bad "$1" "$2" "decodes to UTF-16 text, not to the file. PowerShell 5 writes UTF-16 for > and Out-File, and base64 of that is still valid base64, so it is caught here instead. Encode the bytes: [Convert]::ToBase64String([IO.File]::ReadAllBytes('<file>'))"
            return 1 ;;
        77*)
            signing_env_bad "$1" "$2" "starts with a UTF-8 byte-order mark, so it is base64 of a PowerShell 7 Out-File result rather than of the file. Encode the bytes: [Convert]::ToBase64String([IO.File]::ReadAllBytes('<file>'))"
            return 1 ;;
    esac
    return 0
}

signing_env_resolve_one() {
    # $1 canonical name. Exports it when a candidate is set. Records it in
    # _SIGNING_ENV_UNSET when none is. Returns 0 either way; _SIGNING_ENV_INVALID
    # records malformed data, which is a different failure from absence.
    _canonical=$1
    _kind=$(signing_env_kind "$_canonical")
    _source=''
    _raw=''

    # Collect every candidate that is set, not just the first. Two names for one
    # value is the common mess (IOS_DISTRIBUTION_P12_BASE64 and
    # IOS_DISTRIBUTION_CERTIFICATE_BASE64 both created); if they disagree, one of
    # them is a stale paste and the run would silently use whichever sorted
    # first. Say so, and fail, rather than pick.
    _set=''
    _distinct=''
    for _candidate in $(signing_env_candidates "$_canonical"); do
        _candidate_raw=$(signing_env_get "$_candidate") || continue
        if [ -n "$_candidate_raw" ]; then
            _set="$_set $_candidate"
            case $_distinct in
                '') _distinct=$(signing_env_clean "$_candidate_raw") ;;
                *)
                    if [ "$(signing_env_clean "$_candidate_raw")" != "$_distinct" ]; then
                        _distinct='DIFFER'
                    fi ;;
            esac
            if [ -z "$_source" ]; then
                _source=$_candidate
                _raw=$_candidate_raw
            fi
        fi
    done

    if [ -z "$_source" ]; then
        _SIGNING_ENV_UNSET="$_SIGNING_ENV_UNSET $_canonical"
        return 0
    fi

    if [ -z "$(printf '%s' "$_raw" | tr -d '\r\n[:space:]')" ]; then
        _SIGNING_ENV_UNSET="$_SIGNING_ENV_UNSET $_canonical"
        printf '%s\n' "warning: $_canonical ($(signing_env_name "$_source")) is whitespace only, which is paste damage; treating it as unset." >&2
        return 0
    fi

    if [ "$_distinct" = DIFFER ]; then
        _SIGNING_ENV_INVALID=1
        printf '%s\n' "error: two secrets supply $_canonical and they hold different values:" >&2
        for _candidate in $_set; do
            printf '%s\n' "         $(signing_env_name "$_candidate")" >&2
        done
        printf '%s\n' "       One of them is stale. Delete the wrong one, or make them match; $_canonical would otherwise be chosen by name order, silently." >&2
        # Still export the preferred one so a later step fails on a real problem
        # rather than on an unset variable.
    else
        # Identical duplicates are harmless; name them so the clutter is visible.
        _count=0
        for _candidate in $_set; do _count=$((_count + 1)); done
        if [ "$_count" -gt 1 ]; then
            printf '%s\n' "note: $_canonical is supplied by $(signing_env_list_names "$_set"); they hold the same value, so either works. Deleting one is tidier." >&2
        fi
    fi

    if [ "$_kind" = password ]; then
        # A password is used as given. CR/LF cannot be part of one typed at a
        # prompt and always mean paste damage, so they go. A leading or trailing
        # space could in principle be real, so it is kept - and reported, because
        # a stray space is also the shape of a bad paste and produces an opaque
        # "security import" failure rather than a message about the password.
        _value=$(printf '%s' "$_raw" | tr -d '\r\n')
        if [ -z "$(signing_env_trim "$_value")" ]; then
            # A password of nothing but whitespace is paste damage in every real
            # case. Using it would fail the .p12 import with MacOS error -25293,
            # which says nothing about the secret that caused it.
            _SIGNING_ENV_UNSET="$_SIGNING_ENV_UNSET $_canonical"
            printf '%s\n' "warning: $_canonical ($(signing_env_name "$_source")) is whitespace only, which is paste damage rather than a password; treating it as unset."
            return 0
        fi
        if [ "$_value" != "$_raw" ]; then
            printf '%s\n' "note: $_canonical ($(signing_env_name "$_source")) ended with a newline; removed it."
        fi
        if [ "$_value" != "$(signing_env_trim "$_value")" ]; then
            printf '%s\n' "warning: $_canonical ($(signing_env_name "$_source")) begins or ends with a space. It is used unchanged; if the .p12 fails to import, look here first."
        fi
    else
        _value=$(signing_env_clean "$_raw")
        if [ -z "$_value" ]; then
            _SIGNING_ENV_UNSET="$_SIGNING_ENV_UNSET $_canonical"
            printf '%s\n' "warning: $_canonical ($(signing_env_name "$_source")) is whitespace only, which is paste damage; treating it as unset."
            return 0
        fi
        case $_kind in
            key_id)
                case $_value in
                    *[!A-Za-z0-9]*)
                        signing_env_bad "$_canonical" "$_source" "must be alphanumeric only; App Store Connect key IDs are ten letters and digits" ;;
                esac ;;
            issuer_id)
                case $_value in
                    *[!A-Za-z0-9-]*)
                        signing_env_bad "$_canonical" "$_source" "must be an Issuer ID: letters, digits and dashes only" ;;
                esac ;;
            *)
                signing_env_check_base64 "$_canonical" "$_source" "$_value" ;;
        esac
        if [ "$_value" != "$_raw" ]; then
            printf '%s\n' "note: $_canonical ($(signing_env_name "$_source")) had surrounding whitespace or a byte-order mark; removed it."
        fi
    fi

    export "$_canonical=$_value"
    # Report the source by name so a mismatch is visible in the log. The source
    # name is recorded even when it is the preferred spelling, because "which
    # secret did this actually read?" is the question that took three failed runs.
    printf '%s\n' "$_canonical <- $(signing_env_name "$_source")"
    return 0
}

signing_env_resolve() {
    # Export the canonical names from whichever candidates are set. Returns
    # non-zero when a value is present but malformed. Absence is not an error
    # here: which names are required depends on the signing mode.
    #
    # With arguments, only those names are resolved and validated. That matters
    # for `unsigned`: it is documented as a credentials-free build check, so a
    # half-configured secret must not fail it, and neither must a stale one.
    if [ "$#" -gt 0 ]; then
        _names=$*
    else
        _names="P12_BASE64 P12_PASSWORD PROFILE_BASE64 ASC_KEY_ID ASC_ISSUER_ID ASC_KEY_BASE64"
    fi
    _SIGNING_ENV_INVALID=0
    _SIGNING_ENV_UNSET=''
    for _canonical in $_names; do
        signing_env_resolve_one "$_canonical"
    done
    if [ -z "$_SIGNING_ENV_UNSET" ]; then
        printf '%s\n' 'All required signing and upload secrets are set.'
    fi
    # Nothing is printed for an unset name here. The caller reports it with the
    # secret names to create - signing_env_missing - because the canonical name
    # is an internal alias. Printing both produced a log where "Not set:
    # PROFILE_BASE64" appeared above the explanation, reading as two faults.
    [ "$_SIGNING_ENV_INVALID" -eq 0 ]
}

signing_env_missing() {
    # One line per unset canonical name, naming every secret that would satisfy
    # it. This is the message a wrong-name secret needs to see.
    #
    # With arguments, only those names are listed - so a manual-signing run does
    # not nag about a name it will never read. Without, everything unset.
    if [ "$#" -gt 0 ]; then
        _wanted=$*
    else
        _wanted=${_SIGNING_ENV_UNSET-}
    fi
    for _canonical in $_wanted; do
        case " ${_SIGNING_ENV_UNSET-} " in
            *" $_canonical "*) ;;
            *) continue ;;
        esac
        _spellings=''
        for _candidate in $(signing_env_candidates "$_canonical"); do
            _name=$(signing_env_name "$_candidate")
            if [ -n "$_spellings" ]; then
                _spellings="$_spellings or $_name"
            else
                _spellings=$_name
            fi
        done
        printf '%s\n' "  - $_canonical: create the secret $_spellings"
    done
}

signing_env_list_names() {
    # SECRET_A SECRET_B -> "A and B". The arguments are variable names from
    # signing_env_candidates, so word splitting here is the intent.
    _out=''
    # shellcheck disable=SC2048
    for _item in $*; do
        _n=$(signing_env_name "$_item")
        case $_out in
            '') _out=$_n ;;
            *) _out="$_out and $_n" ;;
        esac
    done
    printf '%s' "$_out"
}
