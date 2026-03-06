{
    'name': 'Solicitudes de Muestra de Producto',
    'version': '16.0.1.0.0',
    'category': 'Sales/Samples',
    'summary': 'Gestión de solicitudes de muestras de producto para clientes',
    'description': """
        Módulo para gestionar el ciclo de vida de las solicitudes de muestras
        de producto realizadas por los clientes, desde el borrador hasta su
        recepción, rechazo o cancelación.
    """,
    "author": "Global Talent Connections",
    'website': 'https://www.globaltalentsconnection.com/',
    'maintainers': ['Global Talent Connections'],
    'contributors': ['Jean Castro VE. <jeancastro.developerve@gmail.com>'],
    'depends': [
        'base',
        'mail',
        'product',
        'contacts',
    ],
    'data': [
        'security/groups.xml',
        'security/ir.model.access.csv',
        'data/sequences.xml',
        'wizard/reject_wizard_views.xml',
        'views/sample_request_views.xml',
        'views/res_partner_views.xml',
        'views/menus.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
