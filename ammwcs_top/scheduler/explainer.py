"""
Explainability module for AMMWCS scheduling decisions.

Generates human-readable reasons by identifying the dominant
scoring factor for each process.
"""
from typing import Dict


def explain_score(metrics: Dict[str, float], weights: Dict[str, float]) -> str:
    """
    Generate human-readable explanation for a process score.
    
    Identifies which weighted metric contributes most to the score.
    
    Args:
        metrics: Dict with fairness, shortness, interactivity, priority, aging
        weights: Dict with w_fair, w_short, w_inter, w_prio, w_age
    
    Returns:
        Human-readable reason string
    """
    # Compute weighted contributions
    contributions = {
        'fairness': weights['w_fair'] * metrics['fairness'],
        'shortness': weights['w_short'] * metrics['shortness'],
        'interactivity': weights['w_inter'] * metrics['interactivity'],
        'priority': weights['w_prio'] * metrics['priority'],
        'aging': weights['w_age'] * metrics['aging']
    }
    
    # Find dominant factor
    dominant = max(contributions, key=contributions.get)
    dominant_value = contributions[dominant]
    
    # Handle near-zero scores
    if dominant_value < 0.01:
        return "low priority"
    
    # Generate reason based on dominant factor
    reasons = {
        'fairness': _explain_fairness(metrics['fairness']),
        'shortness': "shortest job",
        'interactivity': _explain_interactivity(metrics['interactivity']),
        'priority': "high priority",
        'aging': "starvation prevention"
    }
    
    return reasons.get(dominant, "unknown")


def _explain_fairness(fairness_score: float) -> str:
    """Explain fairness contribution."""
    if fairness_score > 0.7:
        return "very long wait"
    elif fairness_score > 0.4:
        return "long wait"
    else:
        return "fair wait"


def _explain_interactivity(interactivity_score: float) -> str:
    """Explain interactivity contribution."""
    if interactivity_score > 0.7:
        return "very I/O-heavy"
    elif interactivity_score > 0.3:
        return "I/O-bound"
    else:
        return "interactive"


def format_score_breakdown(metrics: Dict[str, float], weights: Dict[str, float]) -> str:
    """
    Format detailed score breakdown for debugging.
    
    Args:
        metrics: Metric values
        weights: Weight values
    
    Returns:
        Multi-line breakdown string
    """
    lines = []
    lines.append("Score Breakdown:")
    
    components = [
        ('Fairness', 'w_fair', 'fairness'),
        ('Shortness', 'w_short', 'shortness'),
        ('Interactivity', 'w_inter', 'interactivity'),
        ('Priority', 'w_prio', 'priority'),
        ('Aging', 'w_age', 'aging')
    ]
    
    for name, w_key, m_key in components:
        contribution = weights[w_key] * metrics[m_key]
        lines.append(
            f"  {name:13s}: {weights[w_key]:.2f} × {metrics[m_key]:.2f} = {contribution:.3f}"
        )
    
    total = sum(weights[w] * metrics[m] for _, w, m in components)
    lines.append(f"  {'Total':13s}: {total:.3f}")
    
    return '\n'.join(lines)
