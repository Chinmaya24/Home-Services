"""
Analytics Routes Blueprint
Provides REST API endpoints for customer analytics and insights
"""

from flask import Blueprint, jsonify, request, render_template, abort
from flask_login import login_required, current_user
from analytics import CustomerAnalytics
from datetime import datetime, timedelta

analytics_bp = Blueprint('analytics', __name__, url_prefix='/api/analytics')


def admin_required(f):
    """Decorator to check if user is an admin or service provider."""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(401)
        if getattr(current_user, 'role', None) not in ('admin', 'provider'):
            abort(403)
        return f(*args, **kwargs)
    return decorated_function


def platform_admin_required(f):
    """Decorator to restrict platform-wide endpoints strictly to admin users."""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            abort(401)
        if getattr(current_user, 'role', None) != 'admin':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function


def _scope_provider_id():
    """Return None for admin (platform-wide) or current_user.id for provider."""
    return None if getattr(current_user, 'role', None) == 'admin' else current_user.id


# ===== Customer Segmentation Endpoints =====

@analytics_bp.route('/segment/<int:user_id>', methods=['GET'])
@login_required
@admin_required
def get_customer_segment(user_id):
    """Get segmentation info for a specific customer"""
    result = CustomerAnalytics.get_customer_segment(user_id, provider_id=_scope_provider_id())
    if result is None:
        return jsonify({'error': 'Customer not found'}), 404
    return jsonify(result)


@analytics_bp.route('/segments', methods=['GET'])
@login_required
@admin_required
def get_all_segments():
    """Get segmentation for all scoped customers"""
    result = CustomerAnalytics.segment_all_customers(provider_id=_scope_provider_id())
    return jsonify(result)


@analytics_bp.route('/segments/summary', methods=['GET'])
@login_required
@admin_required
def get_segments_summary():
    """Get summary statistics of all segments"""
    data = CustomerAnalytics.segment_all_customers(provider_id=_scope_provider_id())
    summary = data['summary']
    
    # Add segment distribution
    segment_dist = {}
    for segment, info in data['segments'].items():
        segment_dist[segment] = info['count']
    
    return jsonify({
        'summary': summary,
        'segment_distribution': segment_dist,
        'timestamp': data['as_of_date']
    })


# ===== Retention & Churn Endpoints =====

@analytics_bp.route('/retention', methods=['GET'])
@login_required
@admin_required
def get_retention():
    """Get retention metrics (cohort analysis)"""
    days = request.args.get('days', default=90, type=int)
    result = CustomerAnalytics.get_retention_metrics(days, provider_id=_scope_provider_id())
    return jsonify(result)


@analytics_bp.route('/churn-risk', methods=['GET'])
@login_required
@admin_required
def get_churn_risk():
    """Get customers at risk of churning"""
    threshold = request.args.get('threshold_days', default=60, type=int)
    result = CustomerAnalytics.get_churn_risk_customers(threshold, provider_id=_scope_provider_id())
    return jsonify(result)


@analytics_bp.route('/churn-risk/<int:user_id>', methods=['GET'])
@login_required
@admin_required
def check_customer_churn_risk(user_id):
    """Check if specific customer is at churn risk"""
    threshold = request.args.get('threshold_days', default=60, type=int)
    all_at_risk = CustomerAnalytics.get_churn_risk_customers(threshold, provider_id=_scope_provider_id())
    
    customer = next((c for c in all_at_risk['customers'] if c['user_id'] == user_id), None)
    if customer is None:
        return jsonify({'at_risk': False, 'user_id': user_id}), 200
    
    return jsonify({
        'at_risk': True,
        'customer': customer,
        'risk_level': (
            'critical' if customer['days_since_last_booking'] > 120 else
            'high' if customer['days_since_last_booking'] > 90 else
            'medium'
        )
    })


# ===== Customer Value Endpoints =====

@analytics_bp.route('/clv', methods=['GET'])
@login_required
@admin_required
def get_clv_analysis():
    """Get customer lifetime value analysis"""
    result = CustomerAnalytics.get_lifetime_value_analysis(provider_id=_scope_provider_id())
    return jsonify(result)


@analytics_bp.route('/clv/top-customers', methods=['GET'])
@login_required
@admin_required
def get_top_customers():
    """Get top customers by lifetime value"""
    limit = request.args.get('limit', default=20, type=int)
    result = CustomerAnalytics.get_lifetime_value_analysis(provider_id=_scope_provider_id())
    return jsonify({
        'top_customers': result['top_customers'][:limit],
        'total_value': result['total_clv'],
        'avg_value': result['avg_clv']
    })


# ===== Engagement Endpoints =====

@analytics_bp.route('/engagement/<int:user_id>', methods=['GET'])
@login_required
@admin_required
def get_engagement_score(user_id):
    """Get engagement score for a customer"""
    result = CustomerAnalytics.get_engagement_score(user_id, provider_id=_scope_provider_id())
    if result is None:
        return jsonify({'error': 'Customer not found'}), 404
    return jsonify(result)


@analytics_bp.route('/engagement', methods=['GET'])
@login_required
@admin_required
def get_all_engagement():
    """Get engagement scores for all scoped customers"""
    provider_id = _scope_provider_id()
    customers = CustomerAnalytics._scoped_customers(provider_id)
    engagement_data = []
    
    for customer in customers:
        score = CustomerAnalytics.get_engagement_score(customer.id, provider_id=provider_id)
        if score:
            engagement_data.append(score)
    
    # Sort by score
    engagement_data.sort(key=lambda x: x['overall_score'], reverse=True)
    
    avg_score = sum([e['overall_score'] for e in engagement_data]) / len(engagement_data) if engagement_data else 0
    
    return jsonify({
        'total_customers': len(engagement_data),
        'avg_engagement_score': round(avg_score, 2),
        'customers': engagement_data,
        'distribution': {
            'high': len([e for e in engagement_data if e['overall_score'] >= 70]),
            'medium': len([e for e in engagement_data if 40 <= e['overall_score'] < 70]),
            'low': len([e for e in engagement_data if e['overall_score'] < 40])
        }
    })


# ===== Recommendations Endpoints =====

@analytics_bp.route('/recommendations/<int:user_id>', methods=['GET'])
@login_required
@admin_required
def get_customer_recommendations(user_id):
    """Get retention recommendations for a customer"""
    result = CustomerAnalytics.get_recommendations(user_id, provider_id=_scope_provider_id())
    if result is None:
        return jsonify({'error': 'Customer not found'}), 404
    return jsonify(result)


@analytics_bp.route('/recommendations', methods=['GET'])
@login_required
@admin_required
def get_all_recommendations():
    """Get recommendations for all scoped customers"""
    provider_id = _scope_provider_id()
    customers = CustomerAnalytics._scoped_customers(provider_id)
    recommendations = []
    
    for customer in customers:
        rec = CustomerAnalytics.get_recommendations(customer.id, provider_id=provider_id)
        if rec and rec['recommendations']:  # Only include if there are recommendations
            recommendations.append(rec)
    
    # Group by priority
    by_priority = {'critical': [], 'high': [], 'medium': [], 'low': []}
    for rec in recommendations:
        for action in rec['recommendations']:
            by_priority[action['priority']].append({
                'user_id': rec['user_id'],
                'segment': rec['segment'],
                **action
            })
    
    return jsonify({
        'total_customers_with_recommendations': len(recommendations),
        'by_priority': by_priority,
        'critical_count': len(by_priority['critical']),
        'high_count': len(by_priority['high']),
        'timestamp': datetime.utcnow().isoformat()
    })


# ===== Dashboard & Reporting Endpoints =====

@analytics_bp.route('/dashboard', methods=['GET'])
@login_required
@admin_required
def get_dashboard_data():
    """Get comprehensive dashboard data"""
    segments = CustomerAnalytics.segment_all_customers()
    churn = CustomerAnalytics.get_churn_risk_customers()
    clv = CustomerAnalytics.get_lifetime_value_analysis()
    
    # Get top at-risk customers
    top_at_risk = churn['customers'][:10]
    
    # Get top customers by value
    top_by_value = clv['top_customers'][:10]
    
    return jsonify({
        'timestamp': datetime.utcnow().isoformat(),
        'overview': {
            'total_customers': segments['summary']['total_customers'],
            'active_customers': segments['summary']['total_active'],
            'active_rate': segments['summary']['active_rate'],
            'churn_rate': segments['summary']['churn_rate'],
            'total_clv': clv['total_clv'],
            'avg_clv': clv['avg_clv']
        },
        'segments': {
            'distribution': {
                segment: info['count'] 
                for segment, info in segments['segments'].items()
            },
            'new_customers': segments['segments']['New']['count'],
            'loyal_customers': segments['segments']['Loyal']['count'],
            'vip_customers': segments['segments']['VIP']['count'],
            'at_risk_customers': segments['segments']['At Risk']['count']
        },
        'risks': {
            'churn_risk_count': churn['at_risk_count'],
            'top_at_risk': top_at_risk
        },
        'value': {
            'distribution': clv['clv_distribution'],
            'top_customers': top_by_value
        }
    })


@analytics_bp.route('/report', methods=['GET'])
@login_required
@admin_required
def export_report():
    """Export full analytics report"""
    report = CustomerAnalytics.export_analytics_report()
    return jsonify(report)


@analytics_bp.route('/health', methods=['GET'])
@login_required
@admin_required
def platform_health():
    """Get platform health metrics"""
    report = CustomerAnalytics.export_analytics_report()
    health = report['platform_health']
    
    # Calculate derived metrics
    completion_rate = 0
    if health['total_bookings'] > 0:
        completion_rate = round((health['completed_bookings'] / health['total_bookings']) * 100, 2)
    
    return jsonify({
        **health,
        'completion_rate': completion_rate,
        'timestamp': datetime.utcnow().isoformat()
    })


# ===== Filter & Search Endpoints =====

@analytics_bp.route('/segments/by-value', methods=['GET'])
@login_required
@admin_required
def get_segments_by_value():
    """Get segments grouped by customer value"""
    min_value = request.args.get('min_value', default=0, type=float)
    max_value = request.args.get('max_value', default=float('inf'), type=float)
    
    clv = CustomerAnalytics.get_lifetime_value_analysis()
    customers = [c for c in clv['top_customers'] + clv['bottom_customers'] 
                 if min_value <= c['total_value'] <= max_value]
    
    return jsonify({
        'filter': {
            'min_value': min_value,
            'max_value': max_value if max_value != float('inf') else 'unlimited'
        },
        'matching_customers': customers,
        'count': len(customers)
    })


@analytics_bp.route('/search', methods=['POST'])
@login_required
@admin_required
def search_analytics():
    """Search across analytics data"""
    query = request.json.get('query', '').lower()
    analytics_type = request.json.get('type', 'all')  # all, segment, clv, risk
    
    results = {
        'query': query,
        'timestamp': datetime.utcnow().isoformat(),
        'results': []
    }
    
    if analytics_type in ['all', 'segment']:
        segments = CustomerAnalytics.segment_all_customers()
        for segment, data in segments['segments'].items():
            for customer in data['customers']:
                if query in customer['username'].lower() or query in (customer['email'] or '').lower():
                    results['results'].append({
                        'type': 'segment',
                        'segment': segment,
                        'customer': customer
                    })
    
    if analytics_type in ['all', 'clv']:
        clv = CustomerAnalytics.get_lifetime_value_analysis()
        for customer in clv['top_customers'] + clv['bottom_customers']:
            if query in customer['username'].lower():
                results['results'].append({
                    'type': 'clv',
                    'customer': customer
                })
    
    if analytics_type in ['all', 'risk']:
        risk = CustomerAnalytics.get_churn_risk_customers()
        for customer in risk['customers']:
            if query in customer['username'].lower() or query in (customer['email'] or '').lower():
                results['results'].append({
                    'type': 'risk',
                    'customer': customer
                })
    
    return jsonify(results)


@analytics_bp.route('/export/csv', methods=['GET'])
@login_required
@admin_required
def export_csv():
    """Export analytics data as CSV"""
    import csv
    from io import StringIO
    
    export_type = request.args.get('type', 'segments')
    
    output = StringIO()
    writer = None
    
    if export_type == 'segments':
        data = CustomerAnalytics.segment_all_customers()
        writer = csv.writer(output)
        writer.writerow(['Username', 'Email', 'Segment', 'Total Bookings', 'Avg Rating', 'Last Booking', 'Total Spent'])
        
        for segment, info in data['segments'].items():
            for customer in info['customers']:
                writer.writerow([
                    customer['username'],
                    customer['email'],
                    segment,
                    customer['total_bookings'],
                    customer['avg_rating'],
                    customer['last_booking_date'],
                    customer['total_spent']
                ])
    
    elif export_type == 'clv':
        data = CustomerAnalytics.get_lifetime_value_analysis()
        writer = csv.writer(output)
        writer.writerow(['Username', 'Total Value', 'Bookings', 'Avg Booking Value'])
        
        for customer in data['top_customers'] + data['bottom_customers']:
            writer.writerow([
                customer['username'],
                customer['total_value'],
                customer['completed_bookings'],
                customer['avg_booking_value']
            ])
    
    elif export_type == 'churn_risk':
        data = CustomerAnalytics.get_churn_risk_customers()
        writer = csv.writer(output)
        writer.writerow(['Username', 'Email', 'Total Bookings', 'Days Since Last', 'Lifetime Value', 'Avg Rating'])
        
        for customer in data['customers']:
            writer.writerow([
                customer['username'],
                customer['email'],
                customer['total_bookings'],
                customer['days_since_last_booking'],
                customer['lifetime_value'],
                customer['avg_rating']
            ])
    
    return {
        'data': output.getvalue(),
        'filename': f'analytics_{export_type}_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.csv'
    }, 200, {
        'Content-Disposition': f'attachment; filename=analytics_{export_type}_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.csv'
    }
