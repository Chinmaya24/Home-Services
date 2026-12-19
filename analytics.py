"""
Customer Segmentation & Retention Analysis Module
Provides insights on customer behavior, segmentation, and retention metrics
"""

from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_
import json
from enum import Enum

class CustomerSegment(Enum):
    """Customer segmentation categories"""
    NEW = "New"  # Created in last 30 days
    ACTIVE = "Active"  # Booked in last 30 days
    LOYAL = "Loyal"  # Multiple bookings (3+) in last 90 days
    AT_RISK = "At Risk"  # Previously active but no bookings in 60+ days
    INACTIVE = "Inactive"  # No bookings since creation or over 90 days
    VIP = "VIP"  # High-value customers (5+ bookings, avg rating 4.5+)


class CustomerAnalytics:
    """Main analytics class for customer insights"""

    @staticmethod
    def _scoped_customers(provider_id=None):
        """Return all customers (admin) or only customers who booked with provider_id."""
        from app import User, Booking
        if provider_id is None:
            return User.query.filter_by(role='customer').all()
        return (
            User.query.join(Booking, Booking.user_id == User.id)
            .filter(User.role == 'customer', Booking.provider_id == provider_id)
            .distinct()
            .all()
        )

    @staticmethod
    def get_customer_segment(user_id: int, as_of_date=None, provider_id=None) -> dict:
        """
        Determine which segment a customer belongs to.

        Args:
            user_id: Customer ID
            as_of_date: Date to evaluate segment (default: today)
            provider_id: Optional provider ID to scope metrics to a single provider

        Returns:
            Dictionary with segment info and metrics
        """
        from app import db, User, Booking, Review, Favorite, Service

        if as_of_date is None:
            as_of_date = datetime.utcnow()

        user = User.query.get(user_id)
        if not user or user.role != 'customer':
            return None

        # Get booking stats
        booking_query = Booking.query.filter_by(user_id=user_id)
        if provider_id is not None:
            booking_query = booking_query.filter_by(provider_id=provider_id)
        bookings = booking_query.all()
        if provider_id is not None and not bookings:
            return None
        completed_bookings = [b for b in bookings if b.status == 'Completed']

        # Time-based metrics
        days_since_signup = (as_of_date - user.created_at).days

        # Recent activity (last 30 days)
        thirty_days_ago = as_of_date - timedelta(days=30)
        recent_bookings = [b for b in bookings if b.timestamp >= thirty_days_ago]

        # Activity in last 60 days
        sixty_days_ago = as_of_date - timedelta(days=60)
        bookings_60_days = [b for b in bookings if b.timestamp >= sixty_days_ago]

        # Activity in last 90 days
        ninety_days_ago = as_of_date - timedelta(days=90)
        bookings_90_days = [b for b in bookings if b.timestamp >= ninety_days_ago]

        # Calculate average rating
        reviews_query = Review.query.join(Booking, Review.booking_id == Booking.id).filter(Booking.user_id == user_id)
        if provider_id is not None:
            reviews_query = reviews_query.filter(Booking.provider_id == provider_id)
        reviews = reviews_query.all()
        avg_rating = sum([r.rating for r in reviews]) / len(reviews) if reviews else 0

        if provider_id is not None:
            favorites_count = (
                Favorite.query.join(Service, Favorite.service_id == Service.id)
                .filter(Favorite.user_id == user_id, Service.provider_id == provider_id)
                .count()
            )
        else:
            favorites_count = Favorite.query.filter_by(user_id=user_id).count()

        # Determine segment
        if days_since_signup <= 30:
            segment = CustomerSegment.NEW
        elif len(bookings_90_days) >= 5 and avg_rating >= 4.5:
            segment = CustomerSegment.VIP
        elif len(bookings_90_days) >= 3:
            segment = CustomerSegment.LOYAL
        elif len(recent_bookings) > 0:
            segment = CustomerSegment.ACTIVE
        elif len(bookings) > 0 and len(bookings_60_days) == 0:
            segment = CustomerSegment.AT_RISK
        else:
            segment = CustomerSegment.INACTIVE

        return {
            'user_id': user_id,
            'segment': segment.value,
            'total_bookings': len(bookings),
            'completed_bookings': len(completed_bookings),
            'bookings_30_days': len(recent_bookings),
            'bookings_90_days': len(bookings_90_days),
            'avg_rating': round(avg_rating, 2),
            'days_since_signup': days_since_signup,
            'last_booking_date': max([b.timestamp for b in bookings]).date() if bookings else None,
            'total_spent': sum([b.service_obj.price if b.service_obj else 0 for b in completed_bookings]),
            'favorites_count': favorites_count
        }

    @staticmethod
    def segment_all_customers(as_of_date=None, provider_id=None) -> dict:
        """
        Segment all customers into categories.

        Returns:
            Dictionary with segment distribution and lists
        """
        from app import db, User, Booking, Review, Favorite, Service

        if as_of_date is None:
            as_of_date = datetime.utcnow()

        customers = CustomerAnalytics._scoped_customers(provider_id)

        segments = {
            segment.value: {'count': 0, 'customers': [], 'metrics': {}}
            for segment in CustomerSegment
        }

        all_metrics = {
            'total_customers': len(customers),
            'total_active': 0,
            'avg_customer_value': 0,
            'churn_rate': 0
        }

        total_value = 0
        at_risk_count = 0

        for customer in customers:
            segment_info = CustomerAnalytics.get_customer_segment(customer.id, as_of_date, provider_id=provider_id)
            if segment_info:
                segment_name = segment_info['segment']
                segments[segment_name]['count'] += 1
                segments[segment_name]['customers'].append({
                    'id': customer.id,
                    'username': customer.username,
                    'email': customer.email,
                    **segment_info
                })

                total_value += segment_info['total_spent']
                if segment_name in ['Active', 'Loyal', 'VIP']:
                    all_metrics['total_active'] += 1
                if segment_name == 'At Risk':
                    at_risk_count += 1

        all_metrics['avg_customer_value'] = (
            round(total_value / len(customers), 2) if len(customers) > 0 else 0
        )
        all_metrics['churn_rate'] = (
            round((at_risk_count / len(customers)) * 100, 2) if len(customers) > 0 else 0
        )
        all_metrics['active_rate'] = (
            round((all_metrics['total_active'] / len(customers)) * 100, 2) if len(customers) > 0 else 0
        )

        return {
            'segments': segments,
            'summary': all_metrics,
            'as_of_date': as_of_date.isoformat()
        }

    @staticmethod
    def get_retention_metrics(days: int = 90, provider_id=None) -> dict:
        """
        Calculate retention metrics over specified period.

        Args:
            days: Number of days to analyze (default: 90)
            provider_id: Optional provider ID to scope metrics to a single provider

        Returns:
            Dictionary with retention metrics
        """
        from app import db, User, Booking, Review, Favorite, Service

        cutoff_date = datetime.utcnow() - timedelta(days=days)

        # Customers created in the period
        new_customers_query = User.query.filter(
            and_(
                User.role == 'customer',
                User.created_at >= cutoff_date
            )
        )
        if provider_id is not None:
            new_customers_query = new_customers_query.join(
                Booking, Booking.user_id == User.id
            ).filter(Booking.provider_id == provider_id).distinct()
        new_customers = new_customers_query.all()

        cohort_dates = {}
        for customer in new_customers:
            cohort = customer.created_at.replace(hour=0, minute=0, second=0, microsecond=0)
            if cohort not in cohort_dates:
                cohort_dates[cohort] = []
            cohort_dates[cohort].append(customer.id)

        # Calculate retention for each cohort
        retention_data = {}
        for cohort_date, customer_ids in sorted(cohort_dates.items()):
            cohort_size = len(customer_ids)
            retention_by_day = {}

            for day in range(0, min(days, 90), 7):  # Weekly retention
                check_date = cohort_date + timedelta(days=day)
                retained = 0

                for cid in customer_ids:
                    q = Booking.query.filter(
                        and_(
                            Booking.user_id == cid,
                            Booking.timestamp <= check_date
                        )
                    )
                    if provider_id is not None:
                        q = q.filter(Booking.provider_id == provider_id)
                    if q.count() > 0:
                        retained += 1

                retention_by_day[f"day_{day}"] = {
                    'count': retained,
                    'rate': round((retained / cohort_size * 100), 2) if cohort_size > 0 else 0
                }

            retention_data[cohort_date.date().isoformat()] = {
                'cohort_size': cohort_size,
                'retention': retention_by_day
            }

        return {
            'period_days': days,
            'cohort_retention': retention_data,
            'total_new_customers': len(new_customers),
            'date_range': {
                'start': cutoff_date.isoformat(),
                'end': datetime.utcnow().isoformat()
            }
        }

    @staticmethod
    def get_churn_risk_customers(threshold_days: int = 60, provider_id=None) -> dict:
        """
        Identify customers at risk of churning.

        Args:
            threshold_days: Days without booking to consider at risk
            provider_id: Optional provider ID to scope metrics to a single provider

        Returns:
            List of at-risk customers with details
        """
        from app import db, User, Booking, Review, Favorite, Service

        threshold_date = datetime.utcnow() - timedelta(days=threshold_days)

        # Customers with bookings but none recently
        at_risk = []

        customers = CustomerAnalytics._scoped_customers(provider_id)

        for customer in customers:
            total_q = Booking.query.filter_by(user_id=customer.id)
            recent_q = Booking.query.filter(
                and_(
                    Booking.user_id == customer.id,
                    Booking.timestamp >= threshold_date
                )
            )
            if provider_id is not None:
                total_q = total_q.filter_by(provider_id=provider_id)
                recent_q = recent_q.filter(Booking.provider_id == provider_id)
            total_bookings = total_q.count()
            recent_bookings = recent_q.count()

            # At risk: has booked before but not recently
            if total_bookings > 0 and recent_bookings == 0:
                last_q = Booking.query.filter_by(user_id=customer.id)
                if provider_id is not None:
                    last_q = last_q.filter_by(provider_id=provider_id)
                last_booking = last_q.order_by(Booking.timestamp.desc()).first()

                days_since_last = (datetime.utcnow() - last_booking.timestamp).days

                completed_q = Booking.query.filter_by(user_id=customer.id, status='Completed')
                if provider_id is not None:
                    completed_q = completed_q.filter_by(provider_id=provider_id)

                reviews_q = Review.query.join(Booking, Review.booking_id == Booking.id).filter(Booking.user_id == customer.id)
                if provider_id is not None:
                    reviews_q = reviews_q.filter(Booking.provider_id == provider_id)

                if provider_id is not None:
                    fav_count = (
                        Favorite.query.join(Service, Favorite.service_id == Service.id)
                        .filter(Favorite.user_id == customer.id, Service.provider_id == provider_id)
                        .count()
                    )
                else:
                    fav_count = Favorite.query.filter_by(user_id=customer.id).count()

                at_risk.append({
                    'user_id': customer.id,
                    'username': customer.username,
                    'email': customer.email,
                    'total_bookings': total_bookings,
                    'last_booking_date': last_booking.timestamp.date(),
                    'days_since_last_booking': days_since_last,
                    'lifetime_value': sum([
                        b.service_obj.price if b.service_obj else 0
                        for b in completed_q.all()
                    ]),
                    'favorite_services': fav_count,
                    'avg_rating': round(sum([
                        r.rating for r in reviews_q.all()
                    ]) / max(total_bookings, 1), 2)
                })

        # Sort by days since last booking
        at_risk.sort(key=lambda x: x['days_since_last_booking'], reverse=True)

        return {
            'threshold_days': threshold_days,
            'at_risk_count': len(at_risk),
            'at_risk_rate': round((len(at_risk) / max(len(customers), 1)) * 100, 2),
            'customers': at_risk
        }

    @staticmethod
    def get_lifetime_value_analysis(provider_id=None) -> dict:
        """
        Analyze customer lifetime value distribution.

        Returns:
            Metrics on CLV distribution and top customers
        """
        from app import db, User, Booking, Review, Favorite, Service

        customers = CustomerAnalytics._scoped_customers(provider_id)
        clv_data = []

        for customer in customers:
            completed_q = Booking.query.filter(
                and_(
                    Booking.user_id == customer.id,
                    Booking.status == 'Completed'
                )
            )
            if provider_id is not None:
                completed_q = completed_q.filter(Booking.provider_id == provider_id)
            completed_bookings = completed_q.all()

            total_value = sum([
                b.service_obj.price if b.service_obj else 0
                for b in completed_bookings
            ])

            if total_value > 0 or len(completed_bookings) > 0:
                clv_data.append({
                    'user_id': customer.id,
                    'username': customer.username,
                    'total_value': total_value,
                    'completed_bookings': len(completed_bookings),
                    'avg_booking_value': round(total_value / len(completed_bookings), 2) if completed_bookings else 0,
                    'favorite_categories': list(set([
                        b.service_obj.category.name if b.service_obj and b.service_obj.category else 'Unknown'
                        for b in completed_bookings
                    ]))
                })

        # Sort by CLV
        clv_data.sort(key=lambda x: x['total_value'], reverse=True)

        total_clv = sum([c['total_value'] for c in clv_data])
        avg_clv = total_clv / len(clv_data) if clv_data else 0

        return {
            'total_customers_with_value': len(clv_data),
            'total_clv': total_clv,
            'avg_clv': round(avg_clv, 2),
            'top_customers': clv_data[:20],  # Top 20
            'bottom_customers': clv_data[-20:] if len(clv_data) > 20 else [],
            'clv_distribution': {
                'high_value': len([c for c in clv_data if c['total_value'] >= avg_clv * 2]),
                'medium_value': len([c for c in clv_data if avg_clv <= c['total_value'] < avg_clv * 2]),
                'low_value': len([c for c in clv_data if c['total_value'] < avg_clv])
            }
        }

    @staticmethod
    def get_engagement_score(user_id: int, provider_id=None) -> dict:
        """
        Calculate engagement score for a customer (0-100).

        Args:
            user_id: Customer ID
            provider_id: Optional provider ID to scope metrics to a single provider

        Returns:
            Engagement score and breakdown
        """
        from app import db, User, Booking, Review, Favorite, Service

        user = User.query.get(user_id)
        if not user or user.role != 'customer':
            return None

        if provider_id is not None:
            has_booking = Booking.query.filter_by(user_id=user_id, provider_id=provider_id).first()
            if not has_booking:
                return None

        score = 0
        components = {}

        # Booking frequency (max 30 points)
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        recent_q = Booking.query.filter(
            and_(
                Booking.user_id == user_id,
                Booking.timestamp >= thirty_days_ago
            )
        )
        if provider_id is not None:
            recent_q = recent_q.filter(Booking.provider_id == provider_id)
        recent_bookings = recent_q.count()
        booking_score = min(recent_bookings * 10, 30)
        components['booking_frequency'] = booking_score
        score += booking_score

        # Review participation (max 20 points)
        total_q = Booking.query.filter_by(user_id=user_id)
        reviews_q = Review.query.join(Booking, Review.booking_id == Booking.id).filter(Booking.user_id == user_id)
        if provider_id is not None:
            total_q = total_q.filter_by(provider_id=provider_id)
            reviews_q = reviews_q.filter(Booking.provider_id == provider_id)
        total_bookings = total_q.count()
        review_list = reviews_q.all()
        review_count = len(review_list)
        review_score = (review_count / max(total_bookings, 1)) * 20 if total_bookings > 0 else 0
        components['review_participation'] = round(review_score, 1)
        score += review_score

        # Favorites usage (max 20 points)
        if provider_id is not None:
            favorites = (
                Favorite.query.join(Service, Favorite.service_id == Service.id)
                .filter(Favorite.user_id == user_id, Service.provider_id == provider_id)
                .count()
            )
        else:
            favorites = Favorite.query.filter_by(user_id=user_id).count()
        favorite_score = min(favorites * 5, 20)
        components['favorites_usage'] = favorite_score
        score += favorite_score

        # Rating given (max 15 points)
        avg_rating = sum([r.rating for r in review_list]) / review_count if review_count else 0
        rating_score = (avg_rating / 5.0) * 15
        components['quality_ratings'] = round(rating_score, 1)
        score += rating_score

        # Account completeness (max 15 points)
        completeness_score = 0
        if user.phone:
            completeness_score += 5
        if user.address:
            completeness_score += 5
        if user.email_verified:
            completeness_score += 5
        components['account_completeness'] = completeness_score
        score += completeness_score

        return {
            'user_id': user_id,
            'overall_score': round(min(score, 100), 1),
            'components': {k: round(v, 1) for k, v in components.items()},
            'engagement_level': (
                'High' if score >= 70 else
                'Medium' if score >= 40 else
                'Low'
            ),
            'max_possible_score': 100
        }

    @staticmethod
    def get_recommendations(user_id: int, provider_id=None) -> dict:
        """
        Generate personalized recommendations for retention.

        Args:
            user_id: Customer ID
            provider_id: Optional provider ID to scope metrics to a single provider

        Returns:
            List of recommended actions
        """
        from app import db, User, Booking, Review, Favorite, Service

        segment_info = CustomerAnalytics.get_customer_segment(user_id, provider_id=provider_id)
        engagement = CustomerAnalytics.get_engagement_score(user_id, provider_id=provider_id)

        if not segment_info or not engagement:
            return None

        recommendations = []

        segment = segment_info['segment']
        engagement_level = engagement['engagement_level']

        # Segment-based recommendations
        if segment == CustomerSegment.NEW.value:
            recommendations.append({
                'priority': 'high',
                'type': 'onboarding',
                'message': 'Welcome new customer - Send onboarding email with platform tips',
                'action': 'send_onboarding_email'
            })
            recommendations.append({
                'priority': 'high',
                'type': 'incentive',
                'message': 'Offer first-time discount (10-15%) to encourage booking',
                'action': 'apply_new_customer_discount'
            })

        elif segment == CustomerSegment.AT_RISK.value:
            recommendations.append({
                'priority': 'critical',
                'type': 'retention',
                'message': 'Win-back campaign - Offer personalized discount',
                'action': 'send_winback_offer'
            })
            recommendations.append({
                'priority': 'high',
                'type': 'engagement',
                'message': 'Send personalized service recommendations based on history',
                'action': 'send_service_recommendations'
            })

        elif segment == CustomerSegment.VIP.value:
            recommendations.append({
                'priority': 'high',
                'type': 'loyalty',
                'message': 'Enroll in VIP loyalty program with exclusive benefits',
                'action': 'add_to_vip_program'
            })
            recommendations.append({
                'priority': 'medium',
                'type': 'premium',
                'message': 'Offer early access to new premium services',
                'action': 'send_premium_offer'
            })

        # Engagement-based recommendations
        if engagement_level == 'Low':
            recommendations.append({
                'priority': 'high',
                'type': 're_engagement',
                'message': 'Low engagement - Send engagement email with incentives',
                'action': 'send_reengagement_email'
            })

        if engagement['components']['review_participation'] < 5:
            recommendations.append({
                'priority': 'medium',
                'type': 'feedback',
                'message': 'Request reviews - Encourage user to share feedback',
                'action': 'request_review'
            })

        if engagement['components']['favorites_usage'] < 5:
            recommendations.append({
                'priority': 'low',
                'type': 'feature_adoption',
                'message': 'Promote favorites feature - Help user discover saved services',
                'action': 'promote_favorites'
            })

        # Sort by priority
        priority_order = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3}
        recommendations.sort(key=lambda x: priority_order[x['priority']])

        return {
            'user_id': user_id,
            'segment': segment,
            'engagement_level': engagement_level,
            'recommendations': recommendations,
            'generated_at': datetime.utcnow().isoformat()
        }

    @staticmethod
    def export_analytics_report(provider_id=None) -> dict:
        """
        Generate comprehensive analytics report for export.

        Returns:
            Complete analytics report
        """
        from app import db, User, Booking, Review, Favorite, Service

        if provider_id is None:
            platform_health = {
                'total_customers': User.query.filter_by(role='customer').count(),
                'total_providers': User.query.filter_by(role='provider').count(),
                'total_bookings': Booking.query.count(),
                'completed_bookings': Booking.query.filter_by(status='Completed').count(),
                'active_services': Service.query.count(),
            }
        else:
            platform_health = {
                'total_customers': len(CustomerAnalytics._scoped_customers(provider_id)),
                'total_providers': 1,
                'total_bookings': Booking.query.filter_by(provider_id=provider_id).count(),
                'completed_bookings': Booking.query.filter_by(provider_id=provider_id, status='Completed').count(),
                'active_services': Service.query.filter_by(provider_id=provider_id).count(),
            }

        return {
            'generated_at': datetime.utcnow().isoformat(),
            'customer_segmentation': CustomerAnalytics.segment_all_customers(provider_id=provider_id),
            'retention_metrics': CustomerAnalytics.get_retention_metrics(provider_id=provider_id),
            'churn_risk': CustomerAnalytics.get_churn_risk_customers(provider_id=provider_id),
            'clv_analysis': CustomerAnalytics.get_lifetime_value_analysis(provider_id=provider_id),
            'platform_health': platform_health,
        }
