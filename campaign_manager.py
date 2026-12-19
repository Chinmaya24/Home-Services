"""
Customer Campaign Manager
Automated campaign execution based on analytics insights
"""

from datetime import datetime, timedelta
from enum import Enum
from app import db, User, Booking, Review
from analytics import CustomerAnalytics, CustomerSegment

class CampaignType(Enum):
    """Types of retention campaigns"""
    WINBACK = "winback"  # For at-risk customers
    VIP_LOYALTY = "vip_loyalty"  # For VIP customers
    REENGAGEMENT = "reengagement"  # For low engagement
    ONBOARDING = "onboarding"  # For new customers
    UPSELL = "upsell"  # For loyal customers
    FEEDBACK = "feedback"  # Request reviews


class Campaign:
    """Campaign configuration"""
    def __init__(self, campaign_type: CampaignType, name: str, description: str):
        self.type = campaign_type
        self.name = name
        self.description = description
        self.created_at = datetime.utcnow()
        self.recipients = []
        self.sent_count = 0
        self.metrics = {}
    
    def add_recipient(self, user_id: int, personalization: dict = None):
        """Add a customer to campaign"""
        self.recipients.append({
            'user_id': user_id,
            'personalization': personalization or {},
            'sent_at': None,
            'opened': False,
            'clicked': False
        })
    
    def get_summary(self):
        """Get campaign summary"""
        return {
            'type': self.type.value,
            'name': self.name,
            'description': self.description,
            'created_at': self.created_at.isoformat(),
            'total_recipients': len(self.recipients),
            'sent_count': self.sent_count,
            'metrics': self.metrics
        }


class CampaignManager:
    """Manages customer retention campaigns"""
    
    campaigns = {}  # In-memory campaign storage (use DB in production)
    
    @staticmethod
    def create_winback_campaign():
        """Create automated win-back campaign for at-risk customers"""
        campaign = Campaign(
            CampaignType.WINBACK,
            "Win-Back Campaign",
            "Re-engage customers with no bookings for 60+ days"
        )
        
        # Get at-risk customers
        at_risk = CustomerAnalytics.get_churn_risk_customers(threshold_days=60)
        
        for customer in at_risk['customers']:
            # Personalization based on customer history
            personalization = {
                'name': customer['username'],
                'lifetime_value': customer['lifetime_value'],
                'days_inactive': customer['days_since_last_booking'],
                'discount_tier': (
                    'premium' if customer['lifetime_value'] > 500 else
                    'standard' if customer['lifetime_value'] > 200 else
                    'basic'
                )
            }
            campaign.add_recipient(customer['user_id'], personalization)
        
        campaign_id = f"winback_{datetime.utcnow().timestamp()}"
        CampaignManager.campaigns[campaign_id] = campaign
        
        return campaign_id, campaign
    
    @staticmethod
    def create_vip_loyalty_campaign():
        """Create VIP loyalty program enrollment campaign"""
        campaign = Campaign(
            CampaignType.VIP_LOYALTY,
            "VIP Loyalty Program",
            "Enroll high-value customers in premium loyalty program"
        )
        
        # Get VIP customers
        segments = CustomerAnalytics.segment_all_customers()
        vip_customers = segments['segments'][CustomerSegment.VIP.value]['customers']
        
        for customer in vip_customers:
            personalization = {
                'name': customer['username'],
                'total_bookings': customer['total_bookings'],
                'avg_rating': customer['avg_rating'],
                'total_spent': customer['total_spent']
            }
            campaign.add_recipient(customer['user_id'], personalization)
        
        campaign_id = f"vip_loyalty_{datetime.utcnow().timestamp()}"
        CampaignManager.campaigns[campaign_id] = campaign
        
        return campaign_id, campaign
    
    @staticmethod
    def create_reengagement_campaign():
        """Create re-engagement campaign for low engagement customers"""
        campaign = Campaign(
            CampaignType.REENGAGEMENT,
            "Re-Engagement Campaign",
            "Boost engagement for customers with low activity scores"
        )
        
        from app import User
        customers = User.query.filter_by(role='customer').all()
        
        for customer in customers:
            engagement = CustomerAnalytics.get_engagement_score(customer.id)
            
            # Only target low engagement
            if engagement and engagement['overall_score'] < 40:
                personalization = {
                    'name': customer.username,
                    'engagement_score': engagement['overall_score'],
                    'engagement_level': engagement['engagement_level'],
                    'main_issue': max(
                        engagement['components'].items(),
                        key=lambda x: 30 - x[1]  # Find lowest score
                    )[0]
                }
                campaign.add_recipient(customer.id, personalization)
        
        campaign_id = f"reengagement_{datetime.utcnow().timestamp()}"
        CampaignManager.campaigns[campaign_id] = campaign
        
        return campaign_id, campaign
    
    @staticmethod
    def create_onboarding_campaign():
        """Create onboarding campaign for new customers"""
        campaign = Campaign(
            CampaignType.ONBOARDING,
            "New Customer Onboarding",
            "Welcome new customers and encourage first booking"
        )
        
        # Get new customers (created in last 30 days, no bookings yet)
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        new_customers = User.query.filter(
            User.created_at >= thirty_days_ago,
            User.role == 'customer'
        ).all()
        
        for customer in new_customers:
            # Check if they have bookings
            bookings = Booking.query.filter_by(user_id=customer.id).count()
            
            if bookings == 0:  # No bookings yet
                personalization = {
                    'name': customer.username,
                    'signup_date': customer.created_at.isoformat(),
                    'days_since_signup': (datetime.utcnow() - customer.created_at).days,
                    'email': customer.email
                }
                campaign.add_recipient(customer.id, personalization)
        
        campaign_id = f"onboarding_{datetime.utcnow().timestamp()}"
        CampaignManager.campaigns[campaign_id] = campaign
        
        return campaign_id, campaign
    
    @staticmethod
    def create_upsell_campaign():
        """Create upsell campaign for loyal customers"""
        campaign = Campaign(
            CampaignType.UPSELL,
            "Upsell Campaign",
            "Offer premium services to loyal customers"
        )
        
        # Get loyal customers
        segments = CustomerAnalytics.segment_all_customers()
        loyal_customers = segments['segments'][CustomerSegment.LOYAL.value]['customers']
        
        for customer in loyal_customers:
            # Get categories they've used
            bookings = Booking.query.filter_by(user_id=customer['user_id']).all()
            categories = set()
            for booking in bookings:
                if booking.service_obj and booking.service_obj.category:
                    categories.add(booking.service_obj.category.name)
            
            personalization = {
                'name': customer['username'],
                'total_bookings': customer['total_bookings'],
                'preferred_categories': list(categories),
                'avg_booking_value': customer['total_spent'] / max(customer['total_bookings'], 1)
            }
            campaign.add_recipient(customer['user_id'], personalization)
        
        campaign_id = f"upsell_{datetime.utcnow().timestamp()}"
        CampaignManager.campaigns[campaign_id] = campaign
        
        return campaign_id, campaign
    
    @staticmethod
    def create_feedback_campaign():
        """Create feedback request campaign for reviewless customers"""
        campaign = Campaign(
            CampaignType.FEEDBACK,
            "Feedback Request Campaign",
            "Request reviews from customers who haven't reviewed"
        )
        
        from app import User
        customers = User.query.filter_by(role='customer').all()
        
        for customer in customers:
            # Get completed bookings without reviews
            completed = Booking.query.filter(
                Booking.user_id == customer.id,
                Booking.status == 'Completed'
            ).all()
            
            reviewed = Review.query.join(Booking, Review.booking_id == Booking.id).filter(Booking.user_id == customer.id).count()
            
            if len(completed) > reviewed:
                personalization = {
                    'name': customer.username,
                    'total_bookings': len(completed),
                    'reviews_given': reviewed,
                    'missing_reviews': len(completed) - reviewed
                }
                campaign.add_recipient(customer.id, personalization)
        
        campaign_id = f"feedback_{datetime.utcnow().timestamp()}"
        CampaignManager.campaigns[campaign_id] = campaign
        
        return campaign_id, campaign
    
    @staticmethod
    def get_campaign(campaign_id: str):
        """Get campaign by ID"""
        return CampaignManager.campaigns.get(campaign_id)
    
    @staticmethod
    def list_campaigns():
        """List all campaigns"""
        return list(CampaignManager.campaigns.values())
    
    @staticmethod
    def delete_campaign(campaign_id: str):
        """Delete a campaign"""
        if campaign_id in CampaignManager.campaigns:
            del CampaignManager.campaigns[campaign_id]
            return True
        return False
    
    @staticmethod
    def send_campaign(campaign_id: str, email_template_func):
        """
        Send campaign to all recipients
        
        Args:
            campaign_id: Campaign ID
            email_template_func: Function to generate email content
                                 (takes recipient dict, returns email content)
        """
        campaign = CampaignManager.get_campaign(campaign_id)
        if not campaign:
            return {'error': 'Campaign not found'}
        
        results = {
            'total': len(campaign.recipients),
            'sent': 0,
            'failed': 0,
            'errors': []
        }
        
        for recipient in campaign.recipients:
            try:
                # Generate email content
                email_content = email_template_func(recipient)
                
                # TODO: Send email using your email service
                # send_email(recipient_email, email_content)
                
                recipient['sent_at'] = datetime.utcnow().isoformat()
                campaign.sent_count += 1
                results['sent'] += 1
                
            except Exception as e:
                results['failed'] += 1
                results['errors'].append({
                    'user_id': recipient['user_id'],
                    'error': str(e)
                })
        
        campaign.metrics = results
        return results
    
    @staticmethod
    def get_campaign_stats(campaign_id: str):
        """Get campaign statistics"""
        campaign = CampaignManager.get_campaign(campaign_id)
        if not campaign:
            return None
        
        return {
            'campaign': campaign.get_summary(),
            'recipients': campaign.recipients,
            'stats': {
                'total': len(campaign.recipients),
                'sent': campaign.sent_count,
                'pending': len(campaign.recipients) - campaign.sent_count,
                'opened': sum(1 for r in campaign.recipients if r['opened']),
                'clicked': sum(1 for r in campaign.recipients if r['clicked']),
                'conversion_rate': (
                    sum(1 for r in campaign.recipients if r['clicked']) / len(campaign.recipients) * 100
                    if campaign.recipients else 0
                )
            }
        }


# Email Template Examples
def winback_email_template(recipient):
    """Generate win-back email content"""
    return f"""
    Subject: We miss you, {recipient['personalization']['name']}!
    
    Dear {recipient['personalization']['name']},
    
    It's been {recipient['personalization']['days_inactive']} days since we last heard from you.
    
    We'd love to welcome you back! To show our appreciation for your past bookings 
    (totaling ${recipient['personalization']['lifetime_value']:.2f}), 
    we're offering you an exclusive {
        '20%' if recipient['personalization']['discount_tier'] == 'premium' else
        '15%' if recipient['personalization']['discount_tier'] == 'standard' else
        '10%'
    } discount on your next booking.
    
    Use code: COMEBACK{'20' if recipient['personalization']['discount_tier'] == 'premium' else '15' if recipient['personalization']['discount_tier'] == 'standard' else '10'}
    
    Book now: [your-app-url]
    """

def vip_email_template(recipient):
    """Generate VIP enrollment email"""
    return f"""
    Subject: You're invited to our VIP Loyalty Program!
    
    Dear {recipient['personalization']['name']},
    
    Congratulations! You've been selected for our VIP Loyalty Program.
    
    With {recipient['personalization']['total_bookings']} bookings and a stellar 
    {recipient['personalization']['avg_rating']}⭐ rating, you've earned exclusive benefits:
    
    ✨ 10% discount on all bookings
    ✨ Priority support 24/7
    ✨ Early access to new services
    ✨ Free premium packages
    
    Total Value: ${recipient['personalization']['total_spent']:.2f}
    
    Join now: [your-app-url]/vip
    """

def reengagement_email_template(recipient):
    """Generate re-engagement email"""
    issue = recipient['personalization']['main_issue'].replace('_', ' ').title()
    return f"""
    Subject: We want to help you get more from our platform
    
    Dear {recipient['personalization']['name']},
    
    We've noticed you haven't been as active lately 
    (engagement score: {recipient['personalization']['engagement_score']}/100).
    
    We're here to help! Here are some tips to get the most value:
    
    1. Browse our {issue} services
    2. Save favorites for quick access
    3. Leave reviews to help others
    4. Explore new service categories
    
    Special offer: 15% off your next booking!
    
    Code: COMEBACK15
    """

def onboarding_email_template(recipient):
    """Generate onboarding email"""
    return f"""
    Subject: Welcome to our home services platform, {recipient['personalization']['name']}!
    
    Dear {recipient['personalization']['name']},
    
    Thank you for joining us {recipient['personalization']['days_since_signup']} days ago!
    
    To help you get started, here's what you can do:
    
    1. 📋 Create your profile
    2. 🔍 Browse services in your area
    3. ⭐ Book your first service
    4. 💰 Enjoy 15% first-booking discount!
    
    Code: FIRST15
    
    Need help? Our team is here 24/7.
    
    Get started: [your-app-url]
    """

def upsell_email_template(recipient):
    """Generate upsell email"""
    categories = ', '.join(recipient['personalization']['preferred_categories'])
    return f"""
    Subject: Discover more services you might love!
    
    Dear {recipient['personalization']['name']},
    
    You've been a loyal customer with {recipient['personalization']['total_bookings']} bookings.
    
    Based on your interest in {categories}, we recommend:
    
    🏠 Premium home packages
    🛠️ Specialized service bundles  
    ✨ Maintenance plans (save 20%)
    
    Average value: ${recipient['personalization']['avg_booking_value']:.2f}
    
    Explore offers: [your-app-url]/premium
    """

def feedback_email_template(recipient):
    """Generate feedback request email"""
    return f"""
    Subject: Share your experience and earn rewards!
    
    Dear {recipient['personalization']['name']},
    
    You've completed {recipient['personalization']['total_bookings']} bookings with us,
    but we're missing reviews for {recipient['personalization']['missing_reviews']} of them.
    
    Your feedback helps us improve and helps other customers make better decisions.
    
    Leave a review and get 50 loyalty points (worth $5 credit)!
    
    Leave review: [your-app-url]/reviews
    
    Thank you!
    """
