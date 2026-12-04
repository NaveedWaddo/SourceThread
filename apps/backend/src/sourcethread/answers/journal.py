"""One atomic SQL cleanup policy for persisted terminal question journals."""

# This is a trusted SQL expression, never interpolated user input. Evaluate against
# the current row inside its terminal UPDATE so a stale worker cannot restore data.
# Promote response metadata before removing raw text, including pre-fix journals.
# Existing usage wins over backfilled values; JSON null token counts stay unknown.
CLEAN_EXECUTION = """
    (execution - 'result')
    || jsonb_build_object('usage',
        CASE WHEN jsonb_typeof(execution->'result')='object'
             THEN jsonb_build_object('generation', (execution->'result') - 'text')
             ELSE '{}'::jsonb END
        || COALESCE((
            SELECT jsonb_object_agg('investigation_' || position, (step->'result') - 'text')
            FROM jsonb_array_elements(COALESCE(execution->'investigation_steps', '[]'::jsonb))
                 WITH ORDINALITY AS steps(step, position)
            WHERE jsonb_typeof(step->'result')='object'
        ), '{}'::jsonb)
        || COALESCE(execution->'usage', '{}'::jsonb))
    || CASE WHEN execution ? 'investigation_steps' THEN jsonb_build_object(
        'investigation_steps', COALESCE((
            SELECT jsonb_agg(step - 'result' ORDER BY position)
            FROM jsonb_array_elements(execution->'investigation_steps')
                 WITH ORDINALITY AS steps(step, position)
        ), '[]'::jsonb)) ELSE '{}'::jsonb END
"""
