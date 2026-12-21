using './main.bicep'

param name = 'stapp-CHANGEME-qsp-prod'
param location = 'centralus'
param sku = 'Free'
param tags = {
  project: 'CHANGEME-qsp'
  env: 'prod'
}
