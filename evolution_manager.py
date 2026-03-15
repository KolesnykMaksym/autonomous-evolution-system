#!/usr/bin/env python3
"""
Evolution Manager - Rate Limiting and Approval Logic
Handles daily limits, cooldowns, and auto-approval for LOW risk evolutions
"""

import json
import os
from datetime import datetime, timezone, timedelta
from typing import Dict, Tuple, Optional

class EvolutionManager:
    """Manages evolution rate limiting and approval workflow"""
    
    DAILY_LIMITS = {
        'LOW': 5,      # Auto-approved, safe changes
        'MEDIUM': 5,   # Require manual review
        'HIGH': 999    # Weekly limit (1/week enforced separately)
    }
    
    COOLDOWN_HOURS = 6  # Minimum time between evolutions
    
    def __init__(self, counter_file: str = "evolution_counter.json"):
        self.counter_file = counter_file
        self.counter = self._load_counter()
    
    def _load_counter(self) -> Dict:
        """Load evolution counter from JSON file"""
        if os.path.exists(self.counter_file):
            with open(self.counter_file, 'r') as f:
                return json.load(f)
        return self._create_default_counter()
    
    def _create_default_counter(self) -> Dict:
        """Create default counter structure"""
        return {
            "date": datetime.now(timezone.utc).date().isoformat(),
            "counts": {"LOW": 0, "MEDIUM": 0, "HIGH": 0},
            "global_count": 0,
            "global_limit": 10,
            "last_evolution": None,
            "cooldown": {
                "enabled": True,
                "hours": self.COOLDOWN_HOURS,
                "next_allowed": None
            }
        }
    
    def check_limits(self, risk_level: str) -> Tuple[bool, str]:
        """Check if evolution is allowed under current limits"""
        # Reset counter if new day
        self._check_reset_daily()
        
        # Check cooldown
        if self.counter['cooldown']['enabled']:
            next_allowed = self.counter['cooldown'].get('next_allowed')
            if next_allowed:
                next_time = datetime.fromisoformat(next_allowed.replace('Z', '+00:00'))
                if datetime.now(timezone.utc) < next_time:
                    remaining = next_time - datetime.now(timezone.utc)
                    hours = remaining.total_seconds() / 3600
                    return False, f"Cooldown active ({hours:.1f}h remaining)"
        
        # Check risk-specific limit
        current_count = self.counter['counts'].get(risk_level, 0)
        limit = self.DAILY_LIMITS.get(risk_level, 0)
        
        if current_count >= limit:
            return False, f"{risk_level} limit reached ({current_count}/{limit})"
        
        # Check global limit
        if self.counter['global_count'] >= self.counter['global_limit']:
            return False, f"Global daily limit reached"
        
        return True, "OK"
    
    def propose_evolution(self, risk_level: str, description: str) -> Tuple[bool, str]:
        """Propose an evolution and check if auto-approved"""
        allowed, reason = self.check_limits(risk_level)
        
        if not allowed:
            return False, f"Rate limit exceeded: {reason}"
        
        # AUTO-APPROVE only LOW risk
        if risk_level == 'LOW':
            self._increment_counter(risk_level)
            return True, "AUTO-APPROVED (LOW risk)"
        else:
            return False, f"Manual review required ({risk_level} risk)"
    
    def _increment_counter(self, risk_level: str):
        """Increment evolution counter"""
        self.counter['counts'][risk_level] += 1
        self.counter['global_count'] += 1
        self.counter['last_evolution'] = datetime.now(timezone.utc).isoformat()
        
        # Set cooldown
        next_allowed = datetime.now(timezone.utc) + timedelta(hours=self.COOLDOWN_HOURS)
        self.counter['cooldown']['next_allowed'] = next_allowed.isoformat()
        
        self._save_counter()
    
    def _check_reset_daily(self):
        """Reset counter if new day"""
        current_date = datetime.now(timezone.utc).date().isoformat()
        if self.counter['date'] != current_date:
            self.counter = self._create_default_counter()
            self.counter['date'] = current_date
            self._save_counter()
    
    def _save_counter(self):
        """Save counter to file"""
        with open(self.counter_file, 'w') as f:
            json.dump(self.counter, f, indent=2)
    
    def status(self) -> str:
        """Get current status report"""
        self._check_reset_daily()
        
        status = f"Current Status:\n"
        status += f"============================================================\n"
        status += f"Date: {self.counter['date']}\n\n"
        
        for risk in ['LOW', 'MEDIUM', 'HIGH']:
            count = self.counter['counts'][risk]
            limit = self.DAILY_LIMITS[risk]
            remaining = limit - count
            status += f"{risk}: {count}/{limit} ({remaining} remaining)\n"
        
        status += f"\nGLOBAL: {self.counter['global_count']}/{self.counter['global_limit']} "
        status += f"({self.counter['global_limit'] - self.counter['global_count']} remaining)\n"
        
        # Cooldown status
        next_allowed = self.counter['cooldown'].get('next_allowed')
        if next_allowed:
            next_time = datetime.fromisoformat(next_allowed.replace('Z', '+00:00'))
            if datetime.now(timezone.utc) < next_time:
                remaining = next_time - datetime.now(timezone.utc)
                status += f"\nCooldown: {remaining.total_seconds()/3600:.1f}h remaining"
            else:
                status += f"\nCooldown: None"
        else:
            status += f"\nCooldown: None"
        
        return status

if __name__ == "__main__":
    import sys
    
    manager = EvolutionManager()
    
    if len(sys.argv) > 1 and sys.argv[1] == "status":
        print(manager.status())
    else:
        print("Usage: python evolution_manager.py status")
