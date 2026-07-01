"""
Smart Query Router
Maps natural language questions to analytics functions
"""

from typing import Dict, Optional, Tuple
from datetime import datetime, timedelta
import re


class SmartQueryRouter:
    """Routes natural language queries to appropriate analytics functions"""

    def __init__(self):
        self.query_patterns = {
            # Dashboard queries
            "dashboard": [
                "dashboard", "overview", "summary", "kpi", "key metrics",
                "how is business", "business doing", "overall performance"
            ],
            # Revenue queries
            "revenue": [
                "revenue", "income", "earning", "sales", "money", "made",
                "collection", "payment", "invoice"
            ],
            # Patient queries
            "patients": [
                "patient", "client", "customer", "visitor", "new patient",
                "patient growth", "male female", "gender"
            ],
            # Appointment queries
            "appointments": [
                "appointment", "booking", "schedule", "no-show", "cancel",
                "busy day", "busiest", "peak", "slow day"
            ],
            # Consultation queries
            "consultations": [
                "consultation", "consult", "visit", "session"
            ],
            # Comparison queries
            "comparison": [
                "compare", "vs", "versus", "difference between",
                "this month vs last month", "growth", "decline"
            ],
            # Trend queries
            "trend": [
                "trend", "over time", "pattern", "monthly", "weekly",
                "chart", "graph"
            ],
            # Top/Best queries
            "top": [
                "top", "best", "highest", "most", "leader", "winner"
            ],
            # Bottom/Worst queries
            "bottom": [
                "worst", "lowest", "least", "bottom", "poorest"
            ],
            # Breakdown queries
            "breakdown": [
                "breakdown", "distribution", "split", "by clinic",
                "by payment mode", "detailed"
            ]
        }

        self.metric_patterns = {
            "revenue": ["revenue", "income", "earning", "sales", "money"],
            "patients": ["patient", "client"],
            "appointments": ["appointment", "booking"],
            "consultations": ["consultation", "consult"]
        }

    def parse_time_period(self, query: str) -> Tuple[Optional[datetime], Optional[datetime], str]:
        """Extract time period from query"""
        now = datetime.now()
        start_date = None
        end_date = now
        period_name = ""

        query_lower = query.lower()

        # Today
        if "today" in query_lower:
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
            period_name = "today"
        # This week
        elif "this week" in query_lower:
            start_date = now - timedelta(days=now.weekday())
            period_name = "this week"
        # Last week
        elif "last week" in query_lower:
            start_date = now - timedelta(days=now.weekday() + 7)
            end_date = now - timedelta(days=now.weekday() + 1)
            period_name = "last week"
        # This month
        elif "this month" in query_lower or "current month" in query_lower:
            start_date = now.replace(day=1)
            period_name = "this month"
        # Last month
        elif "last month" in query_lower or "previous month" in query_lower:
            start_date = (now.replace(day=1) - timedelta(days=1)).replace(day=1)
            end_date = now.replace(day=1) - timedelta(days=1)
            period_name = "last month"
        # This year / YTD
        elif "this year" in query_lower or "year to date" in query_lower or "ytd" in query_lower:
            start_date = now.replace(month=1, day=1)
            period_name = "this year"
        # Last year
        elif "last year" in query_lower:
            start_date = now.replace(year=now.year-1, month=1, day=1)
            end_date = now.replace(year=now.year-1, month=12, day=31)
            period_name = "last year"
        # Last 30 days
        elif "last 30 days" in query_lower or "past 30 days" in query_lower:
            start_date = now - timedelta(days=30)
            period_name = "last 30 days"
        # Last 7 days
        elif "last 7 days" in query_lower or "past week" in query_lower:
            start_date = now - timedelta(days=7)
            period_name = "last 7 days"

        return start_date, end_date, period_name

    def detect_query_type(self, query: str) -> str:
        """Detect what type of query this is"""
        query_lower = query.lower()

        # Check each pattern category
        for query_type, patterns in self.query_patterns.items():
            if any(pattern in query_lower for pattern in patterns):
                return query_type

        return "general"

    def detect_metric(self, query: str) -> Optional[str]:
        """Detect which metric is being asked about"""
        query_lower = query.lower()

        for metric, patterns in self.metric_patterns.items():
            if any(pattern in query_lower for pattern in patterns):
                return metric

        return None

    def is_comparison_query(self, query: str) -> bool:
        """Check if query is asking for comparison"""
        comparison_keywords = [
            "compare", "vs", "versus", "difference", "growth",
            "increase", "decrease", "change", "this month vs last month"
        ]
        return any(kw in query.lower() for kw in comparison_keywords)

    def needs_trend_data(self, query: str) -> bool:
        """Check if query needs trend/chart data"""
        trend_keywords = [
            "trend", "over time", "pattern", "chart", "graph",
            "monthly", "weekly", "daily", "history"
        ]
        return any(kw in query.lower() for kw in trend_keywords)

    def needs_breakdown(self, query: str) -> bool:
        """Check if query needs detailed breakdown"""
        breakdown_keywords = [
            "breakdown", "distribution", "split", "by clinic",
            "by payment", "detailed", "status", "each"
        ]
        return any(kw in query.lower() for kw in breakdown_keywords)

    def needs_top_performers(self, query: str) -> bool:
        """Check if query asks for top/best performers"""
        top_keywords = [
            "top", "best", "highest", "most", "leader",
            "busiest", "winner"
        ]
        return any(kw in query.lower() for kw in top_keywords)

    def needs_bottom_performers(self, query: str) -> bool:
        """Check if query asks for worst/lowest performers"""
        bottom_keywords = [
            "worst", "lowest", "least", "bottom", "poorest",
            "slowest", "least busy"
        ]
        return any(kw in query.lower() for kw in bottom_keywords)

    def route_query(self, query: str) -> Dict:
        """
        Analyze query and determine what analytics to call
        Returns dict with:
        - analytics_function: which function to call
        - time_period: extracted time period
        - needs_comparison: bool
        - needs_trend: bool
        - needs_breakdown: bool
        - metric: which metric (revenue/patients/etc)
        """
        start_date, end_date, period_name = self.parse_time_period(query)
        query_type = self.detect_query_type(query)
        metric = self.detect_metric(query)

        routing = {
            "query": query,
            "query_type": query_type,
            "metric": metric,
            "time_period": {
                "start": start_date,
                "end": end_date,
                "name": period_name
            },
            "needs_comparison": self.is_comparison_query(query),
            "needs_trend": self.needs_trend_data(query),
            "needs_breakdown": self.needs_breakdown(query),
            "needs_top_performers": self.needs_top_performers(query),
            "needs_bottom_performers": self.needs_bottom_performers(query)
        }

        # Determine primary analytics function to call
        if query_type == "dashboard":
            routing["analytics_function"] = "get_dashboard_summary"
        elif query_type == "revenue" or (metric == "revenue" and routing["needs_breakdown"]):
            routing["analytics_function"] = "get_revenue_breakdown"
        elif routing["needs_trend"]:
            routing["analytics_function"] = "get_revenue_trend" if metric == "revenue" else "get_trend"
        elif query_type == "patients" or metric == "patients":
            routing["analytics_function"] = "get_patient_analytics"
        elif query_type == "appointments" or metric == "appointments":
            routing["analytics_function"] = "get_appointment_analytics"
        elif query_type == "consultations" or metric == "consultations":
            routing["analytics_function"] = "get_consultation_analytics"
        elif routing["needs_comparison"]:
            routing["analytics_function"] = "compare_periods"
        else:
            routing["analytics_function"] = "get_dashboard_summary"

        return routing
